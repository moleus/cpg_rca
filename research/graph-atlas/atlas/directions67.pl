use strict;
use warnings FATAL => 'all';
use FindBin;
use lib $FindBin::Bin;
use AtlasTables qw(rows index_by);

my $family=index_by('results/target-families.csv','issue');
my (%audits,%count);
my @out=qw(wave issue repo separate any10 mechanism labels data callOnly forward back mixed long channel);
print join(',',@out),"\n";
for my $r (rows("results/chooser63.csv")) {
    next unless $r->{cohort} eq 'earlier' && $r->{difficult};
    my ($w,$k)=@$r{qw(wave issue)};
    my $f=delete $family->{$k} or die $k;
    my $a=($audits{$w}//=index_by("whole/results/$w/all-audit.csv",'issue'))->{$k};
    my ($d,$l,$u,$b,$m)=@$a{qw(deep_receiver_targets deep_bothcall_targets calls_targets backcall_targets bothcall_targets)};
    die "graph $k" unless $d==$f->{path} && $l==$f->{call} && $r->{labels}==$a->{mapped}
        && $a->{repo} eq $r->{repo} && $b<=$m && $u<=$m && $m<=$l && $l<=$r->{labels};
    my $channel=$u ? ($b ? 'both' : 'forward') : $b ? 'back' : $m ? 'mixed' : $l ? 'long' : 'absent';
    my $only=int(!$r->{any10} && !$d && $l>0);
    $count{all}++;
    $count{only}+=$only;
    $count{separate}++ if $only && $r->{separate};
    print join(',',@$r{qw(wave issue repo separate any10)},$f->{family},$r->{labels},$d,$only,$u,$b,$m,$l,$channel),"\n";
}
die "selection" unless $count{all}==145 && $count{only}==41 && $count{separate}==32;
