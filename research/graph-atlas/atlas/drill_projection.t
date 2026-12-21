use strict;
use warnings;
use Test::More;
use FindBin;
use lib $FindBin::Bin;
use DrillProjection qw(compare_plan projection_report);

sub op { return 'rel#12:LogicalProject.NONE.ANY([]).[](input=rel#11:X,'.$_[0].')' }
my $outer=op('a=$2,b=$3');
my $inner=op('**=$0,c=$1,a=$3');
my $msg='Error while applying rule DrillMergeProjectRule:force_mode, args ['.$outer.', '.$inner.']';
my $err='java.lang.IndexOutOfBoundsException: index (3) must be less than size (3)';
is_deeply(compare_plan($outer,$inner),{width=>3,columns=>[2,3],source=>[0,1,3],bad=>[3]});
is_deeply(compare_plan($outer,op('**=$0,c=$1,a=$3,b=$4'))->{bad},[]);
is_deeply(compare_plan(op('x=$3'),op('x=$0,y=$1'))->{bad},[3]);
ok(!defined compare_plan(op('x=CAST($3)'),$inner));
ok(!defined compare_plan(op('x=$3,'),$inner));
ok(!defined compare_plan(op('x=$-1'),$inner));
ok(!defined compare_plan('other',$inner));
is_deeply((projection_report("$msg\r\nCaused by: $err"))[0],{lines=>1,decoded=>1,outside=>1,paired=>1});
is((projection_report("$msg\n$err\n$msg\n$err"))[0]{paired},2);
is((projection_report("$msg\n$err" =~ s/size \(3\)/size (4)/r))[0]{paired},0);
is((projection_report("$msg\n$err" =~ s/ProjectRule/ScanRule/r))[0]{lines},0);
is((projection_report("$msg\n$err" =~ s/a=\$2/a=CAST(\$2)/r))[0]{decoded},0);
done_testing;
