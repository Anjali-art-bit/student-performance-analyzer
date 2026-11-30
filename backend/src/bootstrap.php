<?php
declare(strict_types=1);
function db(): PDO {
    static $db=null;
    if (!$db) {
        $host=getenv('DB_HOST')?:'127.0.0.1'; $port=getenv('DB_PORT')?:'3306';
        $name=getenv('DB_NAME')?:'student_performance';
        $db=new PDO("mysql:host=$host;port=$port;dbname=$name;charset=utf8mb4",getenv('DB_USER')?:'student_app',getenv('DB_PASSWORD')?:'',[
            PDO::ATTR_ERRMODE=>PDO::ERRMODE_EXCEPTION, PDO::ATTR_DEFAULT_FETCH_MODE=>PDO::FETCH_ASSOC,
            PDO::ATTR_EMULATE_PREPARES=>false
        ]);
    }
    return $db;
}
function query(string $sql,array $args=[]): PDOStatement { $s=db()->prepare($sql);$s->execute($args);return $s; }
function respond(mixed $data,int $status=200): never { http_response_code($status); echo json_encode(['data'=>$data],JSON_THROW_ON_ERROR);exit; }
function fail(string $message,int $status=400): never { http_response_code($status);echo json_encode(['error'=>$message]);exit; }
function body(): array {
    if ((int)($_SERVER['CONTENT_LENGTH']??0)>2_000_000) fail('Request exceeds 2 MB.',413);
    $value=json_decode(file_get_contents('php://input'),true);
    if (!is_array($value)) fail('A JSON object is required.');return $value;
}
function text_field(array $b,string $key,int $max=120): string {
    $s=trim((string)($b[$key]??''));if($s===''||!preg_match('//u',$s)||preg_match_all('/./us',$s)>$max)fail("Invalid $key.",422);return $s;
}
function number_field(array $b,string $key,float $min=0,float $max=1000000): float {
    $n=$b[$key]??null;if(!is_numeric($n)||!is_finite((float)$n)||(float)$n<$min||(float)$n>$max) fail("Invalid $key.",422);return (float)$n;
}
function int_field(array $b,string $key,int $min=1): int {
    $n=number_field($b,$key,$min);if(floor($n)!==$n)fail("$key must be a whole number.",422);return (int)$n;
}
function date_field(array $b,string $key): string {
    $s=text_field($b,$key,10);$d=DateTimeImmutable::createFromFormat('!Y-m-d',$s);
    if(!$d||$d->format('Y-m-d')!==$s)fail("Invalid $key; use YYYY-MM-DD.",422);return $s;
}
function actor(): array {
    $header=$_SERVER['HTTP_AUTHORIZATION']??'';
    if(!preg_match('/^Bearer ([a-f0-9]{64})$/',$header,$m))fail('Please sign in.',401);
    $u=query('SELECT u.* FROM tokens t JOIN users u ON u.id=t.user_id WHERE t.token_hash=? AND t.expires_at>UTC_TIMESTAMP()',[hash('sha256',$m[1])])->fetch();
    if(!$u)fail('Session expired. Please sign in.',401);unset($u['password_hash']);return $u;
}
function require_role(array $u,array $roles): void {if(!in_array($u['role'],$roles,true))fail('You do not have permission for this action.',403);}
function student_scope(array $u): ?int {return $u['role']==='student'?(int)($u['student_id']??0):null;}
function assessment_fields(array $b): array {
    $marks=number_field($b,'marks');$max=number_field($b,'max_marks',0.01);
    if($marks>$max)fail('Marks cannot exceed maximum marks.',422);
    return [int_field($b,'student_id'),int_field($b,'subject_id'),text_field($b,'term',50),text_field($b,'assessment_type',50),$marks,$max,date_field($b,'assessment_date')];
}
