use strict;
use warnings FATAL => 'all';
use FindBin;
use lib $FindBin::Bin;
use LegacyArchive qw(archive_index overlap);
use AtlasTables qw(rows index_by);

my $archive = archive_index(1);
my $mode = shift // 'summary';
my @flags = qw(project key parent fix exact any);
sub flags {
    my @v = overlap($archive,@_);
    return (@v,0 + !!grep { $_ } @v);
}
if ($mode eq 'peer') {
    die "catalogue and casebook projections" unless @ARGV == 2;
    print join(',',qw(source reports),@flags),"\n";
    for my $name (qw(catalogue casebook)) {
        my @input = rows(shift @ARGV);
        my $book = $name eq 'casebook';
        die $name unless @input == ($book ? 3356 : 9066);
        my @total = (0) x @flags;
        my %seen;
        for my $r (@input) {
            die $name if $seen{$r->{issue}}++;
            my @v = flags(@$r{qw(issue repo)},$r->{parent}//'', $r->{fix}//'');
            $total[$_] += $v[$_] for 0..$#flags;
        }
        @total[2..4] = ('') x 3 if $book;
        print join(',',$name,scalar(@input),@total),"\n";
    }
    exit;
}
die 'expected summary, cases, stages or peer' unless !@ARGV && $mode =~ /^(summary|cases|stages)$/;
my $cases = $mode eq 'cases';
my $reconstruction = index_by('results/reconstruction.csv','issue');
die 'reconstruction' unless keys %$reconstruction == 1018;
for my $k (keys %$reconstruction) {
    my ($p,$a) = @{$reconstruction->{$k}}{qw(project base)};
    die $k unless $archive->{source}{$k}{atlas} && $archive->{issue}{$k} =~ m{^\Q$p/$a\E/};
}
my @metrics = qw(primary prior recovered reachable ceiling scored hit);
my @summary = (qw(wave reports projects reused_projects),@flags,@metrics,
    (map {"overlap_$_"} @metrics), (map {"remaining_$_"} @metrics));
my @details = (qw(wave issue repo),@flags,qw(primary prior recovered reachable model rank));
print join(',', $cases ? @details : @summary),"\n" unless $mode eq 'stages';
my $failed = index_by('results/failed-cases.csv','issue');
my @measures = qw(reports pool edits retrieved declared expr mapped value receiver deep hard initialized recovered
    no_path callee caller mixed longer disconnected no_path_miss recovered_ceiling);
my %stats;
sub add_stages {
    my ($f) = @_;
    for my $tag ('total',"label/$f->{label}") {
        my $n = $stats{$tag} //= {};
        $n->{$_} += $f->{$_} for @measures[0..12];
        $n->{recovered_ceiling} += $f->{deep} || $f->{recovered};
        next if $f->{deep};
        ++$n->{no_path};
        ++$n->{$f->{route}};
        ++$n->{no_path_miss} unless $f->{recovered};
    }
}
my %seen;
sub hit { return 0 + ($_[0]>0 && $_[0]<=10) }
my %models = (
    twelfth => ['residual','joint'],
    fourteenth => ['site-cases','checked'],
    fifteenth => ['../transfer/cases','registered'],
    sixteenth => ['evaluation/cases','registered']
);
for my $w (qw(kafka flink zookeeper external reserve next fourth fifth sixth seventh eighth
             ninth tenth eleventh twelfth thirteenth fourteenth fifteenth sixteenth)) {
    my $core = $w =~ /^(kafka|flink|zookeeper)$/;
    my @inputs = rows('results/'.($core ? $w : "$w-pairs").'.csv');
    my $dir = "whole/results/$w";
    my $recent = $w =~ /^(ninth|tenth|eleventh|twelfth|thirteenth|fourteenth|fifteenth|sixteenth)$/;
    my $elig = $recent ? index_by("$dir/eligibility.csv",'issue') : {};
    my $audit = $recent ? index_by("$dir/all-audit.csv",'issue') : {};
    my (%scores,%proj,%old,%n);
    my ($file,$model) = @{$models{$w}//['','']};
    if ($file) {
        for my $r (rows("$dir/$file.csv")) {
            next if ($r->{view}//'all') ne 'all' || !($r->{primary}//1);
            die "$w repeated score" if $scores{$r->{issue}};
            $scores{$r->{issue}} = $r;
        }
    }
    for my $r (@inputs) {
        my ($k,$p,$a,$b) = @$r{qw(issue repo parent fix)};
        $p = $w if $core;
        die $k if $seen{$k}++ || $a !~ /^[0-9a-f]{40}$/ || $b !~ /^[0-9a-f]{40}$/;
        my @v = flags($k,$p,$a,$b);
        my $over = $v[-1];
        $proj{$p} = 1;
        $old{$p} = 1 if $v[0];
        $n{$flags[$_]} += $v[$_] for 0..$#flags;
        my ($primary,$prior,$new,$deep,$rank) = ('') x 5;
        if ($recent) {
            my $e = delete $elig->{$k} or die $k;
            my $d = delete $audit->{$k} or die $k;
            $primary = $e->{primary};
            die $k unless $e->{repo} eq $p && $d->{repo} eq $p && $d->{primary} == $primary;
            if ($primary) {
                $prior = $d->{initialized};
                $deep = 0 + ($d->{deep_receiver_targets} > 0);
                if ($w ne 'sixteenth') {
                    my $f = delete $failed->{$k} or die $k;
                    die $k unless $f->{wave} eq $w && $prior == $f->{initial} && $deep == $f->{deep};
                    $new = $f->{recovered_rank};
                    add_stages($f) unless $over;
                }
                if ($model) {
                    my $s = delete $scores{$k} or die "missing $k";
                    die "$k prior" unless $s->{repo} eq $p && $s->{initialized} == $prior;
                    $rank = $s->{$model};
                }
                my @m = (1,hit($prior),$new eq '' ? 0 : hit($new),$deep,0 + (hit($prior) || $deep),
                    $rank ne '' ? 1 : 0,$rank eq '' ? 0 : hit($rank));
                for my $prefix ('',$over ? 'overlap_' : 'remaining_') {
                    $n{$prefix.$metrics[$_]} += $m[$_] for 0..$#metrics;
                }
            }
        }
        print join(',',$w,$k,$p,@v,$primary,$prior,$new,$deep,$primary ? $model : '',$rank),"\n"
            if $cases && ($over || $primary);
    }
    die "unmatched $w" if keys %$elig || keys %$audit || keys %scores;
    next if $mode ne 'summary';
    @n{qw(wave reports projects reused_projects)} = ($w,scalar(@inputs),scalar(keys %proj),scalar(keys %old));
    for my $prefix ('','overlap_','remaining_') {
        $n{$prefix.$_} = '' for grep { !$recent || ($_ eq 'recovered' && $w eq 'sixteenth')
            || (!$model && /^(scored|hit)$/) } @metrics;
    }
    print join(',',map {$n{$_}//0} @summary),"\n";
}
die "unmatched reports" if keys %$failed || keys %seen != 4846;
if ($mode eq 'stages') {
    print join(',', 'group',@measures),"\n";
    for my $tag (sort keys %stats) {
        my $n = $stats{$tag};
        die "$tag coverage" unless $n->{reports} == $n->{deep} + ($n->{no_path}//0);
        print join(',',$tag,map { $n->{$_}//0 } @measures),"\n";
    }
}
