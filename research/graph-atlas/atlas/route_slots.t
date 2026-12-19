use strict;
use warnings;
use Test::More;
use FindBin;
use lib $FindBin::Bin;
use RouteSlots qw(select_slots evaluate_slots);
use ReportChannels qw(terms);

sub row {
    my ($id,$file,$name,$s,$r,$v,$e)=@_;
    my @a=('X-1',$id,"src/$file.java:1-3 $name",1,$s,(0)x20);
    @a[15,18,20]=($r,$v,$e);
    return \@a;
}
my @rows=(row(1,'ReaderPool','readState',0.9,1,1,1),
    row(2,'ReaderPool','check',0.1,0,3,2),
    row(3,'Remote','readState','',0,8,2),
    row(4,'Other','run',0.4,0,5,4),
    row(5,'Last','copy',0.8,0,-1,1));
my $query=terms('ReaderPool read state');
my $s=select_slots(\@rows,$query);
is_deeply($s,{method=>2,class=>1,route=>3,near=>2},'slots, role exclusion and raw exact path');
my $x=evaluate_slots(\@rows,$s,{$rows[2][2]=>1});
is($x->{initialized},5,'empty prior tied at zero');
is($x->{joint},3,'outside prior retains eligibility');
is($x->{near_joint_n},2,'duplicate proposal consumes one place');
is($x->{near_joint},2,'order by original prior within tier');
is($x->{path},5,'unrelated path cannot help');
$x=evaluate_slots(\@rows,$s,{$rows[0][2]=>1});
is($x->{joint},4,'root remains ranked after promotions');
$x=evaluate_slots(\@rows,$s,{$rows[0][2]=>1,$rows[3][2]=>1});
is($x->{joint},1,'best of two targets');
is(evaluate_slots(\@rows,$s,{})->{joint},0,'unmapped');
my @tie=(row(1,'One','readState',0.5,0,2,2),row(2,'Two','readState',0.5,0,2,2));
is_deeply(select_slots(\@tie,$query),{},'abstain at exact ties');
is(evaluate_slots(\@tie,{},{$tie[0][2]=>1})->{joint},2,'worst tie');
push @tie,row(3,'Three','readState',0.6,0,1,1);
is(select_slots(\@tie,$query)->{method},2,'better option after a tie');
$tie[2][3]=0;
is_deeply(select_slots(\@tie,$query),{},'skip nonproduction');
my @ambiguous=($rows[2],$rows[2]);
is_deeply(select_slots(\@ambiguous,$query),{},'skip ambiguous identity');
is(evaluate_slots(\@ambiguous,{},{$rows[2][2]=>1})->{mapped},0,'ambiguous labels omitted');
done_testing;
