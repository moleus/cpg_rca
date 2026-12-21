use strict;
use warnings FATAL => 'all';
use FindBin;
use lib $FindBin::Bin;
use AtlasTables qw(rows index_by);
use List::Util qw(max min sum);

my @edges=map {"edge_$_"} qw(argument assign condition control dimension element exception index indexedBuffer load operand option receiver return store transform unresolvedReceiver use voidReceiver yield);
my @common=qw(parsed syntax methods boundMethods nodes edges decl_local decl_parameter decl_instance decl_static boundAccess unboundAccess sourceInvocations siteSource siteOther siteUncertain unvisitedSites);
my @calls=qw(scannedSites syntheticSites invocations sourceCalls otherCalls uncertainCalls methodEdges);
my @counts=(qw(reports),@common,@calls,qw(no_caller_est explicit_min_est explicit_max_est reports_min_positive),@edges);
my $paths=index_by('results/failed-cases.csv','issue');
my $ceil=index_by('results/path-ceiling.csv',qw(wave group base));
my (%sum,%repo,%ids);
for my $w (qw(ninth tenth eleventh twelfth thirteenth fourteenth fifteenth)) {
    my $folder="whole/results/$w";
    my $graphs=index_by("$folder/graphs.csv",qw(issue view));
    my $trees=index_by("results/$w-census.csv",'issue');
    for my $a (rows("$folder/all-audit.csv")) {
        my $k=$a->{issue};
        my $t=delete $trees->{$k};
        die "tree $k" if !$t || $ids{$k}++ || ($repo{$t->{repo}}//=$w) ne $w || $t->{repo} ne $a->{repo}
            || $t->{parent}!~/^[0-9a-f]{40}$/ || $t->{java_manifest_sha256} ne $a->{manifest}
            || $a->{parsed}!=$t->{regular_java} || !$a->{built};
        my $g=delete $graphs->{"$k/all"} or die "all $k";
        my $p=delete $graphs->{"$k/prior"} or die "prior $k";
        for my $r ($g,$p) {
            for my $f (qw(parent tree)) {die "$k $f" if $r->{$f} ne $t->{$f}}
            for my $f (qw(manifest digest)) {die "$k $f" if $r->{$f} ne $a->{$f}}
            for my $f (@common) {
                die "$k $f" if $r->{$f}!=$a->{$f eq 'methods'?'declarations':$f};
            }
            $r->{edge_indexedBuffer}//=0 if $w eq 'twelfth';
            die "count $k" if grep {$r->{$_}!~/^\d+$/ || $r->{$_}!=$g->{$_}} (@calls,@edges);
        }
        die "edges $k" unless sum(@$g{@edges})==$g->{edges};
        die "invocations $k" unless $g->{invocations}==sum(@$g{qw(sourceCalls otherCalls uncertainCalls)})
            && $g->{invocations}==$g->{scannedSites}+$g->{syntheticSites}
            && $g->{scannedSites}+ $g->{unvisitedSites}==$g->{sourceInvocations}
            && $g->{scannedSites}==sum(@$g{qw(siteSource siteOther siteUncertain)})
            && $g->{sourceCalls}>=$g->{siteSource} && $g->{otherCalls}>=$g->{siteOther}
            && $g->{uncertainCalls}>=$g->{siteUncertain} && $g->{methodEdges}<=$g->{sourceCalls};
        $g->{reports}=1;
        $g->{no_caller_est}=$g->{sourceCalls}-$g->{methodEdges};
        $g->{explicit_min_est}=max(0,$g->{siteSource}-$g->{methodEdges});
        $g->{explicit_max_est}=min($g->{siteSource},$g->{no_caller_est});
        $g->{reports_min_positive}=0+($g->{explicit_min_est}>0);
        my @groups=('all');
        if ($a->{primary}) {
            my $c=delete $paths->{$k} or die "primary $k";
            push @groups,'primary';
            push @groups,'no_path_miss' if $c->{miss_no_path};
            push @groups,'no_call_miss' if $c->{disconnected};
        }
        my @keys=map {("$w,$_","pooled,$_")} @groups;
        push @keys,"$w,$k" if $w eq 'fifteenth' && $a->{primary};
        for my $key (@keys) {
            $sum{$key}{$_}+=$g->{$_} for @counts;
        }
    }
    die "extras $w" if keys %$trees || keys %$graphs;
}
die 'orphan labels' if keys %$paths;
print join(',',qw(wave group),@counts),"\n";
for my $key (sort keys %sum) {
    my $s=$sum{$key};
    my ($w,$group)=split ',',$key;
    if ($group eq 'all' || $group eq 'primary') {
        my $c=delete $ceil->{"$w/$group/initialized"} or die $key;
        die "reference $key" unless $s->{reports}==$c->{reports} && $s->{methods}==$c->{declarations}
            && $s->{parsed}==$c->{parsed};
    }
    print join(',',$key,@$s{@counts}),"\n";
}
die "missing wave" if grep {m{/(all|primary)/initialized$}} keys %$ceil;
