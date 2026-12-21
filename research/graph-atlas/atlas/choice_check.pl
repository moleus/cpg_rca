use strict;
use warnings FATAL => 'all';
use List::Util qw(sum0);
use FindBin;
use lib $FindBin::Bin;
use AtlasTables qw(rows index_by);
use POSIX qw(isfinite);

sub near {
    my ($a, $b, $msg) = @_;
    die "$msg $a $b" unless isfinite($a) && isfinite($b) && abs($a - $b) < 1e-8;
}

sub hit { return 0 < $_[0] && $_[0] <= 10 ? 1 : 0 }

sub check_top {
    my ($rows, $rank) = @_;
    my %seen;
    my $best;
    for my $r (@$rows) {
        die "duplicate id" if $seen{$r->{id}}++;
        my $place = grep { $_->{score} >= $r->{score} } @$rows;
        die "tie $r->{id}" unless hit($place) && $place == $r->{rank};
        $best = $place if $r->{target} && (!defined($best) || $place < $best);
    }
    die "edited rank $rank" unless ($best // 0) == (hit($rank) ? $rank : 0);
}

sub check_group {
    my ($summary, $model, @cases) = @_;
    my @ranks = map { $_->{$model} } @cases;
    my $n = @ranks;
    my %ref = (
        n => $n, need => int((4 * $n + 4) / 5),
        absent => scalar(grep { !$_ } @ranks),
        gains => scalar(grep { hit($_->{$model}) && !hit($_->{initialized}) } @cases),
        losses => scalar(grep { !hit($_->{$model}) && hit($_->{initialized}) } @cases),
    );
    for my $k (1, 3, 10) {
        $ref{"top$k"} = grep { 0 < $_ && $_ <= $k } @ranks;
    }
    for my $f (keys %ref) {
        die "$model $f" unless $ref{$f} eq $summary->{$f};
    }
    if ($n) {
        my $sum = sum0 map { 0 < $_ && $_ <= 30 ? 1 / $_ : 0 } @ranks;
        near($sum / $n, $summary->{mrr30}, "MRR $model");
    } else {
        die "empty MRR" if length $summary->{mrr30};
    }
}

sub check_scores {
    my ($base, $out, $cases, $audit) = @_;
    my %gold;
    for my $r (rows("$base/targets.tsv.gz")) {
        die "unknown issue" unless exists $cases->{$r->{issue}};
        die "duplicate edit" if $gold{$r->{issue}}{$r->{method}}++;
    }
    my %beta = (context => {}, flow => {});
    for my $r (rows("$out/coefficients.csv")) {
        my ($m, $k, $w) = @$r{qw(model feature weight)};
        die "$m $k" unless exists $beta{$m} && !exists $beta{$m}{$k} && isfinite($w);
        $beta{$m}{$k} = $w;
    }
    die "schema" unless keys(%{$beta{context}}) == 19 && keys(%{$beta{flow}}) == 39;
    for my $f (keys %{$beta{context}}) {
        die $f unless exists $beta{flow}{$f};
    }
    my (%top, %method);
    my $n = 0;
    for my $r (rows("$out/top.tsv")) {
        my ($q, $m, $id) = @$r{qw(issue model id)};
        die "$q $m" unless exists $cases->{$q} && ($m eq 'initialized' || exists $beta{$m});
        my $signature = join "\t", @$r{qw(method target initialized role steps store supply)},
            @$r{sort keys %{$beta{flow}}};
        $method{$q}{$id} //= $signature;
        die "$q $id" unless $method{$q}{$id} eq $signature;
        my $edited = exists $gold{$q}{$r->{method}};
        die "edit $q $id" unless $r->{target} =~ /^[01]$/ && (!$r->{target} || $edited)
            && (!$edited || $r->{target} || $audit->{$q}{ambiguous} > 0);
        my $score = $r->{initialized};
        if ($m ne 'initialized') {
            $score = sum0 map { $r->{$_} * $beta{$m}{$_} } sort keys %{$beta{$m}};
        }
        near($r->{score}, $score, "$q $m $id");
        near(unpack('f',pack('f',$r->{initialized})), $r->{prior_score}, "$q prior");
        die "$q writer" unless $r->{writer} == ($r->{store} && !$r->{role} ? 1 : 0)
            && $r->{supplier} == ($r->{supply} && !$r->{role} ? 1 : 0)
            && $r->{receiver} == ($r->{steps} > 0 ? 1 : 0);
        push @{$top{$q}{$m}}, $r;
        $n++;
    }
    for my $q (keys %$cases) {
        die "gold $q" unless keys(%{$gold{$q} // {}}) == $audit->{$q}{gold};
        for my $m (qw(initialized context flow)) {
            check_top($top{$q}{$m} // [], $cases->{$q}{$m});
        }
    }
    return $n;
}

sub main {
    my ($wave) = @_;
    die "wave" unless $wave =~ /^(twelfth|thirteenth|fourteenth)$/;
    my $base = "whole/results/$wave";
    my $out = "whole/results/choice/$wave";
    my $elig = index_by("$base/eligibility.csv", 'issue');
    my $audit = index_by("$base/all-audit.csv", 'issue');
    my $cases = index_by("$out/cases.csv", 'issue');
    my $groups = index_by("$out/groups.csv", qw(group model));
    my %group = map { $_ => [] } qw(intake clean primary outside unique);
    my @models = qw(initialized distance stored supplied hard context flow);
    my $size = {twelfth=>178, thirteenth=>91, fourteenth=>466}->{$wave};
    die "intake" unless keys(%$elig) == $size && keys(%$audit) == $size && keys(%$cases) == $size;
    for my $q (sort keys %$cases) {
        my ($r, $a, $e) = ($cases->{$q}, $audit->{$q}, $elig->{$q});
        for my $k (qw(repo clean primary unique outside)) {
            die "$q eligibility $k" unless $r->{$k} eq $e->{$k} && $r->{$k} eq $a->{$k};
        }
        die "$q strict" unless $r->{primary} == $e->{strict6} * $e->{clean};
        for my $k (qw(pool mapped initialized distance stored supplied hard)) {
            die "$q audit $k" unless $r->{$k} eq $a->{$k};
        }
        for my $m (@models) {
            die "$q rank $m" unless $r->{$m} =~ /^\d+$/ && $r->{$m} <= $a->{pool};
        }
        $group{$r->{repo}} //= [];
        push @{$group{intake}}, $r;
        push @{$group{clean}}, $r if $r->{clean};
        next unless $r->{primary};
        push @{$group{primary}}, $r;
        push @{$group{$r->{repo}}}, $r;
        for my $g (qw(outside unique)) {
            push @{$group{$g}}, $r if $r->{$g};
        }
    }
    my $n = check_scores($base, $out, $cases, $audit);
    for my $g (sort keys %group) {
        for my $m (@models) {
            my $ref = delete $groups->{"$g/$m"} or die "missing $g $m";
            check_group($ref, $m, @{$group{$g}});
        }
    }
    die "extra group" if keys %$groups;
    print STDERR "$wave $size reports, $n scores, ", scalar(keys %group), " groups\n";
    print "group,control,miss_both,loss,gain,hit_both\n";
    for my $g (qw(primary outside unique), sort grep { !/^(intake|clean|primary|outside|unique)$/ } keys %group) {
        for my $m (qw(initialized context stored supplied)) {
            my @c = (0) x 4;
            for my $r (@{$group{$g}}) {
                ++$c[hit($r->{$m}) + 2 * hit($r->{flow})];
            }
            print join(',', $g, $m, @c), "\n";
        }
    }
}

main(@ARGV) unless caller;
1;
