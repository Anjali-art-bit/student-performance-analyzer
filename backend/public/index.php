<?php
declare(strict_types=1);
require __DIR__.'/../src/bootstrap.php';
header('Content-Type: application/json; charset=utf-8');
header('Cache-Control: no-store');header('X-Content-Type-Options: nosniff');
set_exception_handler(function(Throwable $e){
    try { if(db()->inTransaction()) db()->rollBack(); } catch(Throwable $ignored) {}
    error_log((string)$e);
    if($e instanceof PDOException && $e->getCode()==='23000')fail('Duplicate record or invalid linked student/subject. Remove linked assessments before deleting a subject.',409);
    fail('Service could not complete the request. Check backend logs and database connection.',500);
});
$path=parse_url($_SERVER['REQUEST_URI'],PHP_URL_PATH);$method=$_SERVER['REQUEST_METHOD'];
if($path==='/api/health'&&$method==='GET'){query('SELECT 1');respond(['status'=>'ok','database'=>'connected']);}
if($path==='/api/login'&&$method==='POST'){
    $b=body();$email=strtolower(text_field($b,'email',160));$password=text_field($b,'password',200);
    $identity=hash('sha256',$email.'|'.($_SERVER['REMOTE_ADDR']??''));
    query('DELETE FROM login_attempts WHERE attempted_at < UTC_TIMESTAMP()-INTERVAL 1 DAY');
    $n=query('SELECT COUNT(*) FROM login_attempts WHERE identity_hash=? AND attempted_at>UTC_TIMESTAMP()-INTERVAL 15 MINUTE',[$identity])->fetchColumn();
    if((int)$n>=10)fail('Too many attempts. Try again after 15 minutes.',429);
    $u=query('SELECT * FROM users WHERE email=?',[$email])->fetch();
    if(!$u||!password_verify($password,$u['password_hash'])){query('INSERT INTO login_attempts(identity_hash) VALUES(?)',[$identity]);fail('Invalid email or password.',401);}
    query('DELETE FROM login_attempts WHERE identity_hash=?',[$identity]);
    query('DELETE FROM tokens WHERE expires_at<=UTC_TIMESTAMP()');
    $token=bin2hex(random_bytes(32));query('INSERT INTO tokens VALUES(?,?,UTC_TIMESTAMP()+INTERVAL 8 HOUR)',[hash('sha256',$token),$u['id']]);
    unset($u['password_hash']);respond(['token'=>$token,'user'=>$u]);
}
$u=actor();
if($path==='/api/me'&&$method==='GET')respond($u);
if($path==='/api/logout'&&$method==='POST'){query('DELETE FROM tokens WHERE token_hash=?',[hash('sha256',substr($_SERVER['HTTP_AUTHORIZATION'],7))]);respond(['logged_out'=>true]);}
if($path==='/api/password'&&$method==='POST'){
    $b=body();$old=text_field($b,'current_password',200);$new=text_field($b,'new_password',200);
    if(strlen($new)<10)fail('Password must have at least 10 characters.',422);
    $hash=query('SELECT password_hash FROM users WHERE id=?',[$u['id']])->fetchColumn();
    if(!password_verify($old,$hash))fail('Current password is incorrect.',403);
    db()->beginTransaction();query('UPDATE users SET password_hash=? WHERE id=?',[password_hash($new,PASSWORD_DEFAULT),$u['id']]);query('DELETE FROM tokens WHERE user_id=?',[$u['id']]);db()->commit();respond(['changed'=>true]);
}
if($path==='/api/users'){
    require_role($u,['admin']);
    if($method==='GET')respond(query('SELECT id,name,email,role,student_id FROM users ORDER BY id')->fetchAll());
    if($method==='POST'){
        $b=body();$role=text_field($b,'role',20);if(!in_array($role,['admin','teacher','student'],true))fail('Invalid role.',422);
        $email=strtolower(text_field($b,'email',160));if(!filter_var($email,FILTER_VALIDATE_EMAIL))fail('Invalid email.',422);
        $pw=text_field($b,'password',200);if(strlen($pw)<10)fail('Password must have at least 10 characters.',422);
        $sid=$role==='student'?int_field($b,'student_id'):null;
        query('INSERT INTO users(name,email,password_hash,role,student_id) VALUES(?,?,?,?,?)',[text_field($b,'name'),$email,password_hash($pw,PASSWORD_DEFAULT),$role,$sid]);respond(['id'=>db()->lastInsertId()],201);
    }
}
if(preg_match('#^/api/(students|subjects|assessments|attendance)(?:/([1-9][0-9]*))?$#',$path,$m)){
    $resource=$m[1];$id=isset($m[2])?(int)$m[2]:null;$scope=student_scope($u);
    if($method==='GET'){
        if($id!==null)fail('Use the collection endpoint with filters.',405);
        $args=[];$where=[];
        if($resource==='students'){
            $sql='SELECT * FROM students';if($scope!==null){$where[]='id=?';$args[]=$scope;}
        }elseif($resource==='subjects')$sql='SELECT * FROM subjects';
        elseif($resource==='assessments'){
            $sql='SELECT a.*,s.roll_no,s.name AS student_name,s.class_name,j.name AS subject_name,j.code AS subject_code FROM assessments a JOIN students s ON s.id=a.student_id JOIN subjects j ON j.id=a.subject_id';
            if($scope!==null){$where[]='a.student_id=?';$args[]=$scope;}
        }else{
            $sql='SELECT a.*,s.roll_no,s.name AS student_name,s.class_name FROM attendance a JOIN students s ON s.id=a.student_id';
            if($scope!==null){$where[]='a.student_id=?';$args[]=$scope;}
        }
        if(in_array($resource,['assessments','attendance'],true)&&isset($_GET['term'])&&$_GET['term']!==''){$where[]='a.term=?';$args[]=$_GET['term'];}
        if($where)$sql.=' WHERE '.implode(' AND ',$where);
        $sql.=' ORDER BY '.($resource==='students'||$resource==='subjects'?'id':'a.id');respond(query($sql,$args)->fetchAll());
    }
    require_role($u,$resource==='subjects'?['admin']:['admin','teacher']);
    if($method==='DELETE'&&$id){
        if($resource==='students')require_role($u,['admin']);
        $s=query("DELETE FROM $resource WHERE id=?",[$id]);if(!$s->rowCount())fail('Record not found.',404);respond(['deleted'=>true]);
    }
    if(in_array($method,['POST','PUT'],true)){
        if(($method==='PUT')!==($id!==null))fail('Use POST on collection or PUT with record id.',405);
        if($id&&!query("SELECT id FROM $resource WHERE id=?",[$id])->fetch())fail('Record not found.',404);
        $b=body();
        if($resource==='students'){$cols=['roll_no','name','class_name'];$vals=[text_field($b,'roll_no',50),text_field($b,'name'),text_field($b,'class_name',50)];}
        elseif($resource==='subjects'){$cols=['code','name'];$vals=[text_field($b,'code',30),text_field($b,'name',100)];}
        elseif($resource==='assessments'){$cols=['student_id','subject_id','term','assessment_type','marks','max_marks','assessment_date'];$vals=assessment_fields($b);}
        else{
            $att=int_field($b,'attended',0);$total=int_field($b,'total');if($att>$total)fail('Attendance cannot exceed total classes.',422);
            $cols=['student_id','term','attended','total'];$vals=[int_field($b,'student_id'),text_field($b,'term',50),$att,$total];
        }
        if($id){$sets=implode(',',array_map(fn($c)=>"$c=?",$cols));query("UPDATE $resource SET $sets WHERE id=?",[...$vals,$id]);}
        else{query("INSERT INTO $resource (".implode(',',$cols).') VALUES ('.implode(',',array_fill(0,count($cols),'?')).')',$vals);$id=(int)db()->lastInsertId();}
        respond(['id'=>$id],$method==='POST'?201:200);
    }
    fail('Method not allowed.',405);
}
if($path==='/api/import/assessments'&&$method==='POST'){
    require_role($u,['admin','teacher']);$b=body();$rows=$b['rows']??null;
    if(!is_array($rows)||!array_is_list($rows)||count($rows)<1||count($rows)>2000)fail('Provide 1 to 2000 rows.',422);
    // Validate every row before opening the all-or-nothing transaction.
    $valid=[];foreach($rows as $r){if(!is_array($r))fail('Each row must be an object.',422);$valid[]=assessment_fields($r);}
    db()->beginTransaction();foreach($valid as $vals)query('INSERT INTO assessments(student_id,subject_id,term,assessment_type,marks,max_marks,assessment_date) VALUES(?,?,?,?,?,?,?)',$vals);db()->commit();respond(['inserted'=>count($valid)],201);
}
fail('Endpoint not found.',404);
