use strict;
use warnings FATAL => 'all';
use Test::More;
use FindBin;
use lib $FindBin::Bin;
require "changes44.pl";

my %main=(issue=>'X',wave=>'ninth',repo=>'demo');
my %old=(%main,labels=>1,candidates=>100,separate=>1,difficult=>1,registered=>0,distant=>1);
my %order=(registered=>20,distant=>8,archiveOnly=>50,registered_archive=>10,
    registered_activity=>12,registered_rotated=>22,distant_archive=>12,distant_activity=>6,distant_rotated=>9);
my %pair=(%old,%order,group=>'distant',marked=>3,labeled=>1,registered_anyFile=>1,registered_markedFile=>1,
          distant_anyFile=>1,distant_markedFile=>1);
my %receipt=(%main,records=>4,clockSkip=>1,keySkip=>1,topicSkip=>0,empty=>0,used=>2,supported=>1,
    matchedFiles=>1,eligibleFiles=>8,pool=>100,marked=>3,
    map {$_=>'b'x64} (keys %order,qw(signal selection history order manifest)));
my %edit=(%order,strength=>15,registered_within=>8,distant_within=>4);

sub sample {return check(\%old,\%pair,\%receipt,[\%edit])}
my $r=sample();
is($r->{registered_archive_gain},1,'gain at the boundary');
is($r->{distant_archive_loss},1,'loss under the other comparison');
is($r->{registered_rotated_gain},0,'no gain for rotation');
{
    local $edit{registered_within}=11;
    ok(!eval {sample()} && $@=~/within/,'within file bound');
}
{
    local $pair{distant_markedFile}=0;
    ok(!eval {sample()} && $@=~/ceiling/,'do not drop a prior hit');
}
{
    local $receipt{used}=1;
    ok(!eval {sample()} && $@=~/history/,'account for every change');
}
{
    local $pair{registered_archive}=9;
    ok(!eval {sample()} && $@=~/registered_archive/,'rank check');
}
{
    local $receipt{selection}='';
    ok(!eval {sample()} && $@=~/receipt/,'missing selection digest');
}
{
    local $pair{marked}=0;
    ok(!eval {sample()} && $@=~/support/,'activation check');
}
done_testing;
