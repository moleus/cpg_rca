use strict;
use warnings FATAL => 'all';
use FindBin;
use lib $FindBin::Bin;
use AtlasTables qw(rows index_by);
use List::Util qw(sum);

my @waves=qw(ninth tenth eleventh twelfth thirteenth fourteenth);
my $base='whole/results';
my $site="$base/alternatives";
my $coords=index_by("$site/coordinates-intakes.csv",'issue');
my $primary=index_by("$site/graphs.csv",'issue');
my $rank=index_by("$site/cases.csv",'issue');
my @counts=qw(reports files units modules parsed syntax declarations boundMethods sourceInvocations siteSource siteOther siteUncertain unvisitedSites missing_start missing_selector decl_local decl_parameter decl_instance decl_static boundAccess unboundAccess gold retrieved target_file declared_targets target_expr mapped prior added unmatched pool values_targets receiver_targets deep_receiver_targets hard_targets);
my @binary=qw(retrieved declared_targets target_expr mapped values_targets receiver_targets deep_receiver_targets hard_targets);
my @rankings=qw(initialized supplied hard);
my @columns=(@counts,(map {"any_$_"} @binary),(map {"top10_$_"} @rankings));
my %totals;
sub collect {
    my ($key,$r)=@_;
    my $target=$totals{$key} //= {};
    for my $field (@counts) {
        die "$key $field" unless $r->{$field}=~/^\d+$/;
        $target->{$field}+=$r->{$field};
    }
    $target->{"any_$_"}+=($r->{$_}>0) for @binary;
    $target->{"top10_$_"}+=($r->{$_}>0 && $r->{$_}<=10) for @rankings;
}

my %projects;
for my $wave (@waves) {
    my $folder="$base/$wave";
    my $tree=index_by("results/$wave-census.csv",'issue');
    my $graphs=index_by("$folder/graphs.csv",qw(issue view));
    my $prior=index_by("$folder/prior-audit.csv",'issue');
    my $catalog=index_by("$folder/eligibility.csv",'issue');
    for my $a (rows("$folder/all-audit.csv")) {
        my $k=$a->{issue};
        my $p=delete $prior->{$k};
        my $t=delete $tree->{$k};
        my $c=delete $coords->{$k};
        my $e=delete $catalog->{$k};
        my $name=$a->{repo};
        die "project overlap $name" unless ($projects{$name}//=$wave) eq $wave;
        die "missing $k" unless $p && $t && $c && $e;
        my $modules;
        for my $view (qw(prior all)) {
            my $g=delete $graphs->{"$k/$view"};
            my $r=$view eq 'all' ? $a : $p;
            die "$k $view graph" unless $g && $r->{built}==1 && $g->{methods}==$r->{declarations};
            for my $f (qw(manifest digest parsed boundMethods sourceInvocations siteSource siteOther siteUncertain unvisitedSites)) {
                die "$k $view $f" unless $r->{$f} eq $g->{$f} && $g->{$f} eq $a->{$f};
            }
            $modules=$g->{moduleDescriptors}//0;
            die "$k units" unless $modules+$c->{units}==$c->{files};
        }
        die "$k pin" unless $c->{wave} eq $wave && $c->{repo} eq $name && $t->{repo} eq $name &&
            $c->{parent} eq $t->{parent} && $c->{manifest} eq $t->{java_manifest_sha256} &&
            $a->{manifest} eq $c->{manifest} && $c->{files}==$t->{regular_java} &&
            $c->{files}==$a->{parsed} && $c->{invocations}==$a->{sourceInvocations};
        die "$k partitions" unless sum(@$a{qw(siteSource siteOther siteUncertain unvisitedSites)})==$c->{invocations} &&
            $a->{pool}==$a->{declarations}+$a->{unmatched} && $a->{boundMethods}<=$a->{declarations};
        for my $f (qw(primary repo gold retrieved)) {
            die "$k $f" unless $e->{$f} eq $a->{$f} && $p->{$f} eq $a->{$f};
        }
        my $r={%$c,%$a,reports=>1,modules=>$modules};
        collect("$_,intake",$r) for ($wave,'combined');
        next unless $e->{primary};
        my $g=delete $primary->{$k};
        my $q=delete $rank->{$k};
        die "$k rerun" unless $g && $q && $g->{wave} eq $wave && $g->{digest} eq $a->{digest} &&
            $g->{manifest} eq $a->{manifest} && $g->{methods}==$a->{declarations} &&
            $g->{checkedArguments}==$g->{edge_argument} && !$g->{operandMismatch} && !$g->{siteMissing};
        for my $f (qw(repo pool gold mapped initialized supplied)) {
            die "$k rank $f" unless $a->{$f} eq $q->{$f};
        }
        collect("$_,primary",$r) for ($wave,'combined');
    }
    die "$wave orphan" if keys %$graphs || keys %$prior || keys %$tree || keys %$catalog;
}
die 'unmatched coordinate or ranking' if keys %$coords || keys %$rank || keys %$primary;
die 'coverage' unless $totals{'combined,intake'}{reports}==1443 && $totals{'combined,primary'}{reports}==232;
print join(',',qw(wave group),@columns),"\n";
for my $wave (@waves,'combined') {
    for my $group (qw(intake primary)) {
        print join(',',$wave,$group,@{$totals{"$wave,$group"}}{@columns}),"\n";
    }
}
