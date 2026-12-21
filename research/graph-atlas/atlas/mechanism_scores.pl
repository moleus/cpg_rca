use strict;
use warnings FATAL => 'all';
use FindBin;
use lib $FindBin::Bin;
use AtlasTables qw(rows index_by);

my %family = (
    validation=>['validation_config','configuration','resource existence','validation boundary'],
    representation=>[qw(conversion_schema representation)],
    state=>[qw(checkpoint_state context_transfer)],
    lifecycle=>['lifecycle','registration','resource identity','stale reuse marker'],
    scheduling=>[qw(ordering coordination concurrency)],
    diagnostics=>['failure_handling','observation too late','network_retry'],
    indirect_label=>['field_only','test expectation'],
    unresolved=>[qw(unassessed uncertain)],
);
my %mapped;
for my $name (keys %family) {
    for my $h (@{$family{$name}}) { die $h if $mapped{$h}; $mapped{$h}=$name }
}
my %n=(ninth=>32,tenth=>41,eleventh=>45,twelfth=>26,thirteenth=>9);
my $future=@ARGV==1 && $ARGV[0] eq 'fourteenth';
die "expected no arguments or fourteenth" if @ARGV && !$future;
if ($future) {
    my @cases=rows("whole/results/fourteenth/eligibility.csv");
    die "intake" unless @cases==466;
    %n=(fourteenth=>scalar grep { $_->{primary} } @cases);
    die "empty" unless $n{fourteenth};
}
my @variants=qw(initialized distance stored supplied constant combined hard);
my @fields=(qw(reports required gold mapped values receiver unlimited calls hard_retained hard_loss),
    @variants,qw(supply_gain supply_loss any_top10 graph_or_prior gated gated_gain gated_loss));
my %totals;
my %frames;
for my $src ($future ? ('wrapped-fourteenth') : ('wrapped','wrapped-thirteenth')) {
    for my $r (rows("results/$src.csv")) {
        next unless $n{$r->{wave}} && $r->{primary};
        die 'duplicate frame' if exists $frames{$r->{issue}};
        $frames{$r->{issue}}=$r;
    }
}
sub hit { return $_[0]>0 && $_[0]<=10 ? 1:0 }
my %projects;
for my $w (sort keys %n) {
    my $reviews=$future ? {} : index_by("$w-reviews.csv",'issue');
    my $obs=index_by("results/".($w eq 'ninth' ? 'project' : $w)."-observations.csv",'issue');
    my $total=0;
    for my $r (rows("whole/results/$w/all-audit.csv")) {
        next unless $r->{primary};
        $total++;
        my $q=$r->{issue};
        my $f=delete $frames{$q} or die "$q missing frame";
        my $repo=$r->{repo};
        my $o=delete $obs->{$q} or die "$q observations";
        die "$q log" unless $o->{repo} eq $repo && $o->{lines}>=1;
        $projects{$repo}//=$w;
        die "$repo overlap" unless $projects{$repo} eq $w;
        die "$q membership" unless $r->{clean} && $r->{strict} && !$r->{frame_gold}
            && $r->{mapped}<=$r->{gold} && $r->{gold}==$f->{gold} && $w eq $f->{wave};
        my %score=map { $_=>hit($r->{$_}) } @variants;
        my $prior=$score{initialized};
        my $union=grep { $_ } values %score;
        my $gated=($f->{fixed_frames} && $o->{distinct_lines}>1) ? $score{supplied} : $prior;
        my @groups=('all',"wave/$w","project/$repo");
        unless ($future) {
            my $j=delete $reviews->{$q} or die "$q review";
            my $v=$mapped{$j->{hypothesis}} or die "$q category";
            push @groups,"family/$v";
        }
        push @groups,'no_method' unless $f->{fixed_method};
        push @groups,'no_file' unless $f->{fixed_stem};
        push @groups,$o->{distinct_lines}>1 ? 'log/multiple' : 'log/single';
        push @groups,$f->{fixed_frames} ? 'trace/present' : 'trace/absent';
        push @groups,'roots/'.($r->{logs} ? ($r->{frameCalls} ? 'both' : 'log')
            : ($r->{frameCalls} ? 'frame' : 'neither'));
        unless ($prior) {
            push @groups,'prior_miss';
            my $gap=$r->{values_targets} ? 'values' :
                $r->{receiver_targets} ? 'receiver' :
                $r->{deep_receiver_targets} ? 'unlimited' :
                !$r->{logs} && !$r->{frameCalls} ? 'no_roots' :
                $r->{deep_bothcall_targets} ? 'call_only' : 'unreached';
            push @groups,"gap/$gap";
        }
        for my $group (@groups) {
            my $t=($totals{$group}//={});
            $t->{reports}++;
            $t->{$_}+=$r->{$_} for qw(gold mapped);
            $t->{values}+= $r->{values_targets}>0;
            $t->{receiver}+= $r->{receiver_targets}>0;
            $t->{unlimited}+= $r->{deep_receiver_targets}>0;
            $t->{calls}+= $r->{deep_bothcall_targets}>0;
            $t->{hard_retained}+= $r->{hard_targets}>0;
            $t->{hard_loss}+= $prior && !$r->{hard_targets};
            $t->{$_}+=$score{$_} for @variants;
            $t->{supply_gain}+= !$prior && $score{supplied};
            $t->{supply_loss}+= $prior && !$score{supplied};
            $t->{any_top10}+= $union>0;
            $t->{graph_or_prior}+= $prior || $r->{deep_receiver_targets}>0;
            $t->{gated}+=$gated;
            $t->{gated_gain}+= !$prior && $gated;
            $t->{gated_loss}+= $prior && !$gated;
        }
    }
    die "$w rows" unless $n{$w}==$total && !keys %$reviews;
}
die 'extra frames' if keys %frames;
for my $tag (qw(log trace roots gap family wave project)) {
    next if $future && $tag eq 'family';
    my $count=0;
    $count+=$totals{$_}{reports} for grep { m{^$tag/} } keys %totals;
    die "$tag population" unless $count==$totals{$tag eq 'gap' ? 'prior_miss' : 'all'}{reports};
}
print join(',', 'group',@fields),"\n";
for my $g (sort keys %totals) {
    my $t=$totals{$g};
    $t->{required}=int((4*$t->{reports}+4)/5);
    die $g unless $t->{initialized}+$t->{supply_gain}==$t->{supplied}+$t->{supply_loss};
    die $g unless $t->{initialized}+$t->{gated_gain}==$t->{gated}+$t->{gated_loss};
    print join(',',$g,@$t{@fields}),"\n";
}
