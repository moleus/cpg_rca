use strict;
use warnings FATAL => 'all';
use FindBin;
use lib $FindBin::Bin;
use AtlasTables qw(rows index_by);
use List::Util qw(min);

my $path='whole/results/fourteenth';
my $body='whole/results/body/fourteenth';
my $coverage=index_by("$body/coverage.csv",qw(issue channel));
my $cases=index_by("$body/cases.csv",'issue');
my $reviews=index_by('results/fourteenth-review-audit.csv','issue');
my $cache=index_by('whole/results/body/cache-audit.csv','issue');
my @channels=qw(logs headers frames point mutation);
my @cols=(qw(reports mapped initialized supplied body_mass body_boundary gains losses), map {
    my $c=$_;
    map {$c.'_'.$_} qw(observed edit ten)
} @channels);
push @cols,qw(any_edit any_ten reached_or_positive prior_or_reached_or_positive);
my %stats;
sub hit {return 0+($_[0]>0 && $_[0]<=10)}
for my $a (rows("$path/all-audit.csv")) {
    next unless $a->{primary};
    my $k=$a->{issue};
    my $r=delete $reviews->{$k};
    my $m=delete $cases->{$k};
    my $src=$cache->{$k};
    die "$k record" unless $r && $m && $src->{wave} eq 'fourteenth';
    for my $field (qw(gold pool mapped initialized repo)) {
        die "$k $field" unless $m->{$field} eq $a->{$field};
    }
    die "$k gold" unless $r->{gold}==$a->{gold} && $a->{gold}==$a->{mapped};
    my $init=hit($a->{initialized});
    my $new=hit($m->{boundary});
    my $gap=$init?'hit':$a->{values_targets}?'values':$a->{receiver_targets}?'receiver':
        $a->{deep_receiver_targets}?'unlimited':$a->{deep_bothcall_targets}?'call_only':'unreached';
    my %row=(reports=>1,mapped=>$a->{mapped},initialized=>$init,supplied=>hit($a->{supplied}),
        body_mass=>hit($m->{mass}),body_boundary=>$new,gains=>$new*(1-$init),losses=>$init*(1-$new));
    my @ranked;
    for my $channel (@channels) {
        my $c=delete $coverage->{"$k/$channel"};
        my ($positive,$edits,$oldmiss,$rank)=@$c{qw(positive edits prior_missed_edits rank)};
        die "$k $channel" unless $positive==$src->{$channel} && $positive<=$a->{pool} &&
            $oldmiss<=$edits && $edits<=$a->{gold} && $edits<=$positive && ($edits>0)==($rank>0) && $rank<=$positive;
        $row{$channel.'_observed'}=0+($positive>0);
        $row{$channel.'_edit'}=0+($edits>0);
        $row{$channel.'_ten'}=hit($rank);
        push @ranked,$rank if $rank;
    }
    $row{any_edit}=0+!!@ranked;
    $row{any_ten}=@ranked?hit(min(@ranked)):0;
    $row{reached_or_positive}=0+!!(@ranked || $a->{deep_receiver_targets});
    $row{prior_or_reached_or_positive}=0+!!($row{reached_or_positive} || $init);
    for my $group ('all',"gap/$gap","review/$r->{hypothesis}","project/$a->{repo}") {
        $stats{$group}{$_}+=$row{$_} for @cols;
    }
}
die 'coverage' if keys(%$coverage) || keys(%$cases) || keys(%$reviews) || $stats{all}{reports}!=79;
print join(',',qw(group),@cols),"\n";
for my $group (sort keys %stats) {
    print join(',',$group,@{$stats{$group}}{@cols}),"\n";
}
