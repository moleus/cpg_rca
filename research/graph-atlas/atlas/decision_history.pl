use strict;
use warnings FATAL => 'all';
use FindBin;
use lib $FindBin::Bin;
use AtlasTables qw(rows index_by);
use ApacheFields qw(production);
use DecisionSource qw(decisions);
use List::Util qw(max);
use Time::HiRes qw(usleep);
use Digest::SHA;
chdir "$FindBin::Bin/.." or die $!;
my $dir="whole/results/new-methods";
my $audit=index_by("results/project-new.csv",'issue');
my $pace=$ENV{ATLAS_PACE_MS}//0;
die 'pace' unless $pace=~/^\d+$/;
my (%scores,%gold,%done);
open my $f,'-|','gzip','-dc','whole/results/new-features.tsv.gz' or die $!;
while (<$f>) {
    my ($q,$scope,$key,$score)=split /\t/,$_,5;
    next unless $scope eq 'all';
    die "$q score" unless $score>=0 && !exists $scores{$q}{$key};
    $scores{$q}{$key}=$score;
}
close $f or die $?;
for my $r (rows("whole/results/new-targets.tsv.gz")) {
    $gold{$r->{issue}}{$r->{method}}=1;
}
my @arms=qw(prior predicate forwarded argument);
print join(',',qw(issue pool gold results missing ambiguous links predicates forwarded_count arguments),@arms),"\n";
for my $entry (rows("$dir/inventory.csv")) {
    my $q=$entry->{issue};
    my $check=$audit->{$q} or die $q;
    die $q if $done{$q}++ || $check->{unmatched} || $check->{ambiguous};
    my $path="$dir/$q.all.tsv.gz";
    open my $s,'<:raw',$path or die $!;
    die $q unless Digest::SHA->new(256)->addfile($s)->hexdigest eq $entry->{sha256};
    close $s or die $!;
    my (@base,@valid,@targets);
    my $present=0;
    my $collect=sub {
        my ($id,$key,$role)=@_;
        my ($src)=$key=~/^(.+):\d+-\d+ /;
        $valid[$id]=!$role && production($src);
        $base[$id]=$scores{$q}{$key}//0;
        ++$present if exists $scores{$q}{$key};
        push @targets,$id if exists $gold{$q}{$key};
        usleep($pace*1000) if $pace && $id%1000==0;
    };
    open my $h,'-|','gzip','-dc',$path or die $!;
    my ($stats,@links)=decisions($h,$entry->{values},$collect);
    close $h or die $?;
    my ($digest,$pool,@counts)=@$stats;
    die "$q inventory" unless $digest eq $entry->{graph} && $digest eq $check->{digest} &&
        $pool==$entry->{methods} && $pool==$check->{pool} && $pool==$#base &&
        $present==$check->{prior} && $present==keys %{$scores{$q}} && @targets==$check->{gold} &&
        @targets==keys %{$gold{$q}} && @targets==$check->{mapped};
    my %marks;
    for my $l (@links) {
        my ($id,$kind,$n)=@$l[1,3,6];
        next unless $valid[$id];
        $marks{$kind}{$id}=1;
        $marks{forwarded}{$id}=1 if $kind eq 'predicate' && $n>=2;
    }
    my (@sizes,@ranks);
    for my $arm (@arms) {
        my $flags=$marks{$arm}//{};
        push @sizes,scalar(keys %$flags) unless $arm eq 'prior';
        my @preferred=grep {$flags->{$_}} @targets;
        my $threshold=max(@base[@preferred ? @preferred : @targets]);
        my $rank=0;
        for my $id (1..$pool) {
            my $ahead=$base[$id]>=$threshold;
            ++$rank if @preferred ? $flags->{$id} && $ahead : $flags->{$id} || $ahead;
        }
        push @ranks,$rank;
    }
    die "$q prior" unless $ranks[0]==$check->{initialized};
    print join(',',$q,$pool,scalar(@targets),@counts,@sizes,@ranks),"\n";
}
die "coverage" unless keys(%done)==28 && keys(%done)==keys(%$audit);
