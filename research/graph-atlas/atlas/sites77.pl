use strict;
use warnings FATAL => 'all';
use FindBin;
use lib $FindBin::Bin;
use AtlasTables qw(rows index_by);
use List::Util qw(sum);

my $view=shift // 'groups';
die if @ARGV || $view !~ /^(groups|cases)$/;
my @waves=qw(ninth tenth eleventh twelfth thirteenth fourteenth fifteenth sixteenth seventeenth eighteenth nineteenth twentieth twentyfirst);
my $review=index_by('results/review75.csv','issue');
my $inv=index_by('whole/results/pm-transfer/inventory.csv','issue');
my $cases=index_by('results/chooser63.csv','issue');
my @base=qw(parsed methods boundMethods nodes edges unboundAccess sourceInvocations scannedSites siteSource siteOther siteUncertain unvisitedSites);
my @cols=(@base,qw(stillAttached detached));
my (%seen,%out,%totals);
for my $w (@waves) {
    my $c=index_by("results/$w-census.csv",'issue');
    if ($w eq 'nineteenth') {
        for my $r (rows("results/nineteenth-legacy-census.csv")) {
            die if exists $c->{$r->{issue}};
            $c->{$r->{issue}}=$r;
        }
    }
    my $g=index_by("whole/results/$w/graphs.csv",qw(issue view));
    my $proof;
    for my $k (sort keys %$c) {
        die if $seen{$k}++;
        my $a=delete $g->{"$k/all"} or die $k;
        my $p=delete $g->{"$k/prior"} or die $k;
        my $r=$c->{$k};
        die "parent $k" if grep {$a->{$_} ne $r->{$_}} qw(parent tree repo);
        die "manifest $k" unless $a->{manifest} eq $r->{java_manifest_sha256} && $a->{parsed}==$r->{regular_java};
        my $detail=exists $a->{varSyntax};
        for my $f (qw(parent tree repo manifest digest),@cols) {
            die "drift $k $f" unless ($a->{$f}//'') eq ($p->{$f}//'');
        }
        die "integer $k" if grep {$_!~/^\d+$/} @$a{@base};
        die "count $k" unless $a->{sourceInvocations}==$a->{scannedSites}+$a->{unvisitedSites}
            && $a->{scannedSites}==sum(@$a{qw(siteSource siteOther siteUncertain)});
        if ($detail) {
            $a->{$_}//=0 for qw(stillAttached detached);
            die "identity $k" unless $a->{unvisitedSites}==$a->{stillAttached}+$a->{detached};
        }
        my $side=$detail?'updated':'legacy';
        my @groups=($w,$side,'all');
        if ($cases->{$k} && $cases->{$k}{difficult}) {
            push @groups,$cases->{$k}{cohort} eq 'earlier'?'hard':'laterHard';
            push @groups,'hardSeparate' if $cases->{$k}{separate} && $cases->{$k}{cohort} eq 'earlier';
        }
        if (my $d=delete $review->{$k}) {
            $proof//=index_by("whole/results/turns67/$w-proofs.csv",'issue');
            my $b=$inv->{$k};
            my $v=$proof->{$k};
            die "pool $k" unless $w eq $d->{wave} && $d->{repo} eq $a->{repo}
                && $v->{graph} eq $a->{digest} && $b->{graph} eq $v->{graph}
                && $b->{manifest} eq $a->{manifest} && $b->{gzip} eq $a->{sha256}
                && $b->{pool}==$v->{pool} && $b->{order} eq $v->{order};
            $out{$k}=[$w,$k,$side,@$d{qw(separate edits called)},@$a{@cols},$a->{digest},$b->{stream}];
            push @groups,'review',"review_$side",$a->{unvisitedSites}?'rerun':'completeVisits';
            push @groups,'reviewSeparate' if $d->{separate};
        }
        for my $group (@groups) {
            my $t=$totals{$group}//={};
            $t->{reports}++;
            $t->{affected}+=($a->{unvisitedSites}>0);
            $t->{identityAudited}+=$detail;
            $t->{$_}+=$a->{$_} for ($detail?@cols:@base);
        }
    }
    die if keys %$g;
}
die if keys %$review;
if ($view eq 'cases') {
    print join(',',qw(wave issue visitor separate edits called),@cols,qw(graph stream)),"\n";
    print join(',',map {$_//''} @{$out{$_}}),"\n" for sort keys %out;
} else {
    my @names=(qw(reports affected identityAudited),@cols);
    print join(',','group',@names),"\n";
    for my $key (sort keys %totals) {
        print join(',',$key,map {$_//''} @{$totals{$key}}{@names}),"\n";
    }
}
