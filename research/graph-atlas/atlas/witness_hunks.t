use strict;
use warnings;
use Test::More;
use File::Temp qw(tempfile);
use Digest::SHA qw(sha256_hex);
require './atlas/witness_hunks.pl';
require './atlas/caller_lines.pl';

my ($fh,$path)=tempfile(UNLINK=>1);
my $source=<<'END';
diff --git a/A.java b/A.java
--- a/A.java
+++ b/A.java
@@ -4,2 +4 @@
-old
-other
+new
@@ -7,0 +7 @@
+check
diff --git a/B.java b/B.java
--- a/B.java
+++ b/B.java
@@ -1 +1 @@
-old
+new
END
print $fh $source;
close $fh or die $!;
my $ranges=read_hunks($path,sha256_hex($source));
is_deeply($ranges,{'A.java'=>[[4,2],[7,0]],'B.java'=>[[1,1]]});
eval { read_hunks($path,'bad') };
like($@,qr/integrity/);
my $p={ method=>'A.java:2-10 read', method_id=>31 };
my @nodes = (
    {line=>3,edge=>'argument',argument_site=>10,parallels=>1,id=>1},
    {line=>4,edge=>'use',id=>2},
    {line=>7,edge=>'return',id=>3},
    {line=>9,edge=>'',id=>10}
);
for my $i (0..$#nodes) {
    @{$nodes[$i]}{qw(owner file step)}=(31,'A.java',$i);
}
is_deeply([evidence($p,\@nodes,$ranges)],[0,1,1,1,0,0]);
$nodes[3]{id}=11;
$nodes[1]{owner}=32;
is_deeply([evidence($p,\@nodes,$ranges)],[0,0,1,0,1,0]);
$nodes[0]{parallels}=2;
is_deeply([evidence($p,\@nodes,$ranges)],[0,0,1,0,0,1]);
$nodes[1]{edge}='store';
$nodes[0]{line}=5;
$nodes[2]{line}=8;
is_deeply([evidence($p,\@nodes,$ranges)],[1,1,1,0,0,0]);
is_deeply([boundaries([[7,0]],7,3,7)],[0,0]);
is_deeply([boundaries([[7,0]],8,8,9)],[0,0]);
is_deeply([boundaries([[7,0]],8,7,9)],[0,1]);
my $a='  at p.Worker.accept(Worker.java:30)';
my $b='  at p.Dispatch.send(Dispatch.java:21)';
my $stamp='Mar 11 14:41:36';
is_deeply([adjacent("$stamp\t$a\n$stamp\t$b",1)],[['Dispatch','send',21,'accept']]);
is_deeply([adjacent("$stamp\t$a\n$stamp\t$b",1,1)],[['Dispatch','send',21,'accept','Worker','accept',30]]);
is_deeply([adjacent("$a\n$b",0,1)],[['Dispatch','send',21,'accept','Worker','accept',30]]);
is_deeply([adjacent("$stamp\t$a\n$stamp\t$b")],[]);
is_deeply([adjacent("$a\n$b",1)],[]);
is_deeply([adjacent("$stamp $a\nMar 11 14:41:37 $b",1)],[]);
is_deeply([adjacent("$stamp $a\n$stamp caused by\n$stamp $b",1)],[]);
is_deeply([adjacent("$stamp $a\n$b",1)],[]);
is_deeply([adjacent("Mar 11 24:00:00 $a\nMar 11 24:00:00 $b",1)],[]);
is_deeply([adjacent("$a\n$b")],[['Dispatch','send',21,'accept']]);
is_deeply([adjacent("  at p.Worker.<init>(Worker.java:30)\n$b")],[['Dispatch','send',21,'<init>']]);
is_deeply([adjacent("$a\n\n$b")],[]);
is_deeply([adjacent("$a\nCaused by: Failure\n$b")],[]);
is_deeply([adjacent("  at p.Worker.ac\ncept(Worker.java:30)\n$b")],[['Dispatch','send',21,'accept']]);
my $map={line=>{send=>1,accept=>1}};
is_deeply([callee_check($map,1,'line',{op=>'call',name=>'accept'})],[1,0]);
is_deeply([callee_check($map,1,'line',{op=>'call',name=>'unrelated'})],[0,1]);
is_deeply([callee_check($map,0,'line',{op=>'call',name=>'send'})],[0,0]);
is_deeply([callee_check($map,1,'line',{op=>'throw',name=>'send'})],[0,0]);
done_testing;
