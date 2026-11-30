<?php
declare(strict_types=1);
require __DIR__.'/src/bootstrap.php';
if(PHP_SAPI!=='cli')exit(1);
$pw=getenv('DEMO_PASSWORD');if(!$pw||strlen($pw)<10)die("Set DEMO_PASSWORD with at least 10 characters.\n");
if((int)query('SELECT COUNT(*) FROM users')->fetchColumn()>0){echo "Existing installation: seed skipped.\n";exit;}
db()->beginTransaction();
$names=['Aarav Sharma','Diya Mehta','Kabir Singh','Ananya Rao','Ishaan Verma','Meera Gupta','Rohan Das','Sara Khan','Vivaan Joshi','Aditi Patel','Arjun Kumar','Tara Sen'];
foreach($names as $i=>$name)query('INSERT INTO students(roll_no,name,class_name) VALUES(?,?,?)',['ST'.str_pad((string)($i+1),3,'0',STR_PAD_LEFT),$name,$i<6?'BCA 1-A':'BCA 1-B']);
foreach([['PY','Python Programming'],['DBMS','Database Systems'],['MATH','Mathematics'],['WEB','Web Technology'],['STAT','Statistics']] as $s)query('INSERT INTO subjects(code,name) VALUES(?,?)',$s);
$students=query('SELECT id FROM students ORDER BY id')->fetchAll();$subjects=query('SELECT id FROM subjects ORDER BY id')->fetchAll();
foreach($students as $i=>$s){
 foreach(['Term 1','Term 2'] as $t=>$term){
  foreach($subjects as $j=>$subject){$mark=38+(($i*13+$j*9+$t*7)%59);query('INSERT INTO assessments(student_id,subject_id,term,assessment_type,marks,max_marks,assessment_date) VALUES(?,?,?,?,?,?,?)',[$s['id'],$subject['id'],$term,'Exam',$mark,100,$t?'2026-10-20':'2026-06-20']);}
  query('INSERT INTO attendance(student_id,term,attended,total) VALUES(?,?,?,?)',[$s['id'],$term,30+(($i*3+$t*5)%20),50]);
 }
}
$hash=password_hash($pw,PASSWORD_DEFAULT);
foreach([['Administrator','admin@demo.local','admin',null],['Class Teacher','teacher@demo.local','teacher',null],[$names[0],'student@demo.local','student',$students[0]['id']]] as $a)query('INSERT INTO users(name,email,password_hash,role,student_id) VALUES(?,?,?,?,?)',[$a[0],$a[1],$hash,$a[2],$a[3]]);
db()->commit();echo "Synthetic data and three demo accounts created.\n";
