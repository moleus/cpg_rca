use strict;
use warnings FATAL => 'all';
use FindBin;
use lib $FindBin::Bin;
use AtlasTables qw(rows index_by);
use List::Util qw(any sum);

my @waves=qw(ninth tenth eleventh twelfth thirteenth fourteenth fifteenth sixteenth seventeenth);
my @routes=qw(values receiver deep_values deep_receiver wide log exact raw_exact raw_methods prod_walk);
my @calls=qw(calls backcall bothcall deep_bothcall);
my @steps=qw(retrieved declared_targets target_expr mapped hard_targets);
my @graph=qw(parsed boundMethods nodes edges decl_local decl_parameter decl_instance decl_static boundAccess unboundAccess sourceInvocations siteSource siteOther siteUncertain unvisitedSites);
my @totals=(@graph,qw(declarations prior added unmatched pool gold));
my @counts=qw(prior_hit hard_hit prior_deep prior_line prior_data prior_directed prior_mixed missed_no_path);
my $base='whole/results';
my $recent=index_by("$base/seventeenth/evaluation/cases.csv",'issue');
my $old=index_by('results/archive-cases.csv',qw(wave issue));
my $inputs=index_by("$base/line-transfer/sources.csv",qw(wave issue));
my %needed=map { ($_->{wave}.'/'.$_->{issue})=>1 }
    grep { $_->{wave} ne 'original' } rows("results/typed-observations.csv");
$needed{"seventeenth/$_"}=1 for keys %$recent;
die "input count" unless keys(%needed)==238 && keys(%$inputs)==238;

sub hit { return $_[0]>0 && $_[0]<=10 ? 1:0 }
sub checks {
    my ($k,$s,$a,$g,$c)=@_;
    die "$k record" unless $s && $a && $g && $c && $a->{scope} eq 'remote'
        && $a->{built} && $a->{primary} && $a->{clean} && $a->{strict} && $a->{gold}>0;
    die "$k identity" unless !$s->{error} && $s->{content}=~/^[a-f0-9]{64}$/
        && $s->{observed}=~/^[a-f0-9]{64}$/ && $s->{wave} eq $c->{dataset}
        && $s->{repo} eq $c->{repo} && $g->{repo} eq $s->{repo}
        && $s->{parent} eq $g->{parent} && $c->{parent} eq $g->{parent}
        && $c->{tree} eq $g->{tree} && $s->{roots} eq $g->{roots_sha256}
        && $s->{manifest} eq $c->{java_manifest_sha256} && $s->{manifest} eq $g->{manifest}
        && $s->{paths}==$c->{regular_java} && !$c->{nonregular_java} && $s->{paths}==$g->{parsed}
        && $s->{declarations}==$g->{methods} && $a->{declarations}==$g->{methods};
    for my $field (qw(repo digest version manifest),@graph) {
        die "$k $field" unless $a->{$field} eq $g->{$field};
    }
    die "$k sites" unless $a->{sourceInvocations}==sum(@$a{qw(siteSource siteOther siteUncertain unvisitedSites)});
    die "$k pool" unless $a->{prior}+$a->{added}==$a->{pool}
        && $a->{declarations}+$a->{unmatched}==$a->{pool}
        && $a->{declared_targets}==$a->{gold} && $a->{mapped}==$a->{gold}
        && $a->{initialized}>0 && $a->{initialized}<=$a->{pool}
        && $a->{hard_targets}<=$a->{retrieved} && $a->{hard_targets}<=$a->{receiver_targets}
        && $a->{hard}<=$a->{hard_pool} && !!$a->{hard}==!!$a->{hard_targets};
    for my $f (@steps, map { $_.'_targets' } (@routes,@calls)) {
        die "$k $f" unless $a->{$f}=~/^\d+$/ && $a->{$f}<=$a->{gold};
    }
    die "$k distances" if $a->{receiver_targets}>$a->{deep_receiver_targets}
        || $a->{values_targets}>$a->{deep_values_targets}
        || $a->{bothcall_targets}>$a->{deep_bothcall_targets};
}

sub bounds {
    my ($a)=@_;
    my $p=hit($a->{initialized});
    my $d=$p || $a->{deep_receiver_targets}>0;
    my $l=$d || $a->{raw_exact_targets}>0;
    my $v=$l || any { $a->{$_.'_targets'}>0 } @routes;
    my $c=$v || $a->{calls_targets}>0 || $a->{backcall_targets}>0;
    my $m=$c || $a->{deep_bothcall_targets}>0;
    return map { $_ ? 1:0 } ($p,hit($a->{hard}),$d,$l,$v,$c,$m,!$m);
}

my (%repo,%total,@cases,%ownership);
for my $w (@waves) {
    my $trees=index_by("results/$w-census.csv",'issue');
    my $graphs=index_by("$base/$w/graphs.csv",qw(issue view));
    my $audit=index_by("$base/$w/all-audit.csv",'issue');
    for my $k (sort grep { /^\Q$w\E\// } keys %needed) {
        my (undef,$q)=split m{/},$k;
        my $a=$audit->{$q};
        checks($k,delete($inputs->{$k}),$a,$graphs->{"$q/all"},$trees->{$q});
        die "$k project" unless ($ownership{$a->{repo}} //= $w) eq $w;
        my @groups=($w,'all');
        if ($w ne 'seventeenth') {
            my $r=$old->{$k};
            die "$k overlap" unless $r && $r->{primary} && $r->{repo} eq $a->{repo} && $r->{any}=~/^[01]$/;
            push @groups,'transfer',($r->{any}?'shared':'disjoint');
        } else {
            for my $f (qw(gold repo retrieved initialized mapped pool)) {
                die "$k latest $f" unless $recent->{$q}{$f} eq $a->{$f};
            }
        }
        my %flags;
        @flags{@counts}=bounds($a);
        for my $group (@groups) {
            my $r=$total{$group} //= {};
            ++$r->{reports};
            $repo{$group}{$a->{repo}}=1;
            $r->{$_}+=$a->{$_} for @totals,@steps;
            $r->{$_}+=$flags{$_} for @counts;
            for my $f (@routes,@calls) {
                $r->{$f}+=($a->{$f.'_targets'}>0 ? 1:0);
            }
            $r->{'any_'.$_}+=($a->{$_}>0 ? 1:0) for @steps;
        }
        push @cases,join(',', $w,$q,$a->{repo},($w eq 'seventeenth'?'development':$groups[-1]),@$a{qw(gold retrieved target_expr initialized hard)},
            (map { $a->{$_.'_targets'} } @routes,@calls),@flags{@counts});
    }
}
die "unused inputs" if keys %$inputs;
if (@ARGV==1 && $ARGV[0] eq '--cases') {
    print join(',',qw(wave issue repo overlap gold retrieved target_expr initialized hard),
        (map { $_.'_targets' } @routes,@calls),@counts),"\n";
    print "$_\n" for @cases;
    exit;
}
die "usage: $0 [--cases]" if @ARGV;
my @out=(@totals,@steps,(map { 'any_'.$_ } @steps),@routes,@calls,@counts);
print join(',',qw(group reports repos need),@out),"\n";
for my $group (@waves,qw(transfer shared disjoint all)) {
    my $r=$total{$group};
    print join(',', $group,$r->{reports},scalar keys %{$repo{$group}},int((4*$r->{reports}+4)/5),
        @$r{@out}),"\n";
}
