use strict;
use warnings FATAL => 'all';
use Test::More;
use FindBin;
use lib $FindBin::Bin;
use AtlasTables qw(rows index_by);
require 'flow43.pl';

my %input=(mode=>'values',steps=>3,transfers=>'store load operand',
    local=>0,parameter=>0,instance=>1,static=>0,use=>0,load=>1,store=>1,
    argument=>0,return=>0,receiver=>0,unresolvedReceiver=>0);
is(classify(\%input)->{bridge},1,'field write reaches a read');
my $path={%input,points=>'1@A.java:1/write/x | 2@A.java:2/instance/x | 3@A.java:3/read/x | 4@B.java:4/call/show'};
my @seq=qw(store load operand);
is_deeply(points($path,\@seq),{'store,write,instance'=>1,'load,instance,read'=>1},'paired reads and writes');
for my $bad ('3@A.java:3/read/y','3@A.java:3/write/x','1@A.java:3/read/x') {
    my $copy=$path->{points};
    $copy=~s{3\@A.java:3/read/x}{$bad};
    ok(!eval {points({%input,points=>$copy},\@seq);1},'disagreeing name, shape or repeated node');
}
{
    open my $reader,'-|',$^X,'atlas/flow43.pl','named','endpoints' or die $!;
    open my $existing,'<','results/flow43-endpoints.csv' or die $!;
    local $/;
    is(<$reader>,scalar <$existing>,'reproduce endpoint shapes');
    close $reader or die $!;
    close $existing or die $!;
}
is(classify({%input,instance=>0,static=>1})->{static},1,'static read');
for my $change ({steps=>2},{instance=>0},{use=>1},{store=>2},
    {transfers=>'store operand load'},{transfers=>'store load receiver',receiver=>1}) {
    ok(!eval {classify({%input,%$change});1},'reject inconsistent witness');
}
my $empty={map {$_=>0} keys %input};
is(classify({%$empty,mode=>'receiver',steps=>-1,transfers=>''})->{reached},0,'no path');
is(classify({%$empty,mode=>'receiver',steps=>2,transfers=>'assign use',use=>1})->{localOrParam},
   0,'use does not imply a declaration on this path');
my %expect=(thirteenth=>[235,82,41,18,26,3,6],fourteenth=>[1672,592,245,194,167,67,75],
    fifteenth=>[403,176,51,46,49,11,8],sixteenth=>[117,21,13,6,0,1,3],seventeenth=>[260,176,58,69,28,16,10],
    eighteenth=>[129,20,13,4,1,0,4],nineteenth=>[141,61,37,12,4,2,6],twentieth=>[111,30,16,7,5,2,3],
    twentyfirst=>[549,179,89,25,35,1,5]);
for my $wave(sort keys %expect) {
    for my $mode(qw(summary detail)) {
        my $file="results/$wave-flow43".($mode eq 'detail'?'-issues':'').'.csv';
        open my $reader,'-|',$^X,'atlas/flow43.pl',$wave,$mode or die $!;
        open my $existing,'<',$file or die $!;
        local $/;
        is(<$reader>,scalar <$existing>,"$wave $mode reproduced");
        close $reader or die $!;
        close $existing or die $!;
    }
    my $rows=index_by("results/$wave-flow43.csv",qw(view mode group unit));
    my ($t,$r,$h,$p)=@$rows{map {"all/receiver/$_"} qw(intake/targets intake/reports panel/targets panel/reports)};
    is_deeply([@$t{qw(count reached)},$r->{reached},@$t{qw(bridge localOrParamOnly)},$h->{reached},$p->{count}],
              $expect{$wave},"$wave fixed totals");
    for my $v (values %$rows) {
        is($v->{field},$v->{bridge},'field witnessed by both edges');
        next unless $v->{unit} eq 'targets';
        is($v->{reached}+$v->{missing},$v->{count},'exhaustive');
        is($v->{field}+$v->{noField},$v->{reached},'field partition');
        cmp_ok($v->{crossEdge}+$v->{oneStep},'<=',$v->{reached},'disjoint in these snapshots');
    }
}
done_testing;
