use strict;
use warnings FATAL => 'all';
use FindBin;
use lib $FindBin::Bin;
use AtlasTables qw(rows index_by);
use VariableAudit qw(check_variables);
use List::Util qw(sum);

my $wave=shift//'nineteenth';
die "wave" unless $wave=~/^(eighteenth|nineteenth)$/;
my $root="whole/results/$wave";
my %source=%{index_by("results/$wave-census.csv","issue")};
my %family;
if ($wave eq 'nineteenth') {
    for my $r (rows("results/next-projects.csv")) {
        $family{$r->{repo}}=$r->{scope} eq 'separate'?'separate':'related';
    }
    for my $r (rows("results/nineteenth-legacy-census.csv")) {
        die "repeated case" if exists $source{$r->{issue}};
        $source{$r->{issue}}=$r;
        $family{$r->{repo}}='legacy';
    }
} else {
    %family=map {$_->{repo}=>$_->{family}} rows("$root/families.csv");
}

my $n=$wave eq 'nineteenth'?70:35;
my $content=index_by("$root/source-content.csv","issue");
my $blobs=index_by("$root/blobs.csv","repo");
for my $repo (sort keys %$blobs) {
    my @cases=grep {$_->{repo} eq $repo} values %source;
    my $b=$blobs->{$repo};
    die "files $repo" unless @cases==$b->{reports} && sum(map {$_->{regular_java}} @cases)==$b->{java_occurrences};
}
my $graphs=index_by("$root/graphs.csv",qw(issue view));
my $variables=index_by("$root/variable-census/cases.csv",qw(issue view));
my $elig=index_by("$root/eligibility.csv","issue");
die "stages" unless keys(%source)==$n && keys(%$content)==$n && keys(%$elig)==$n
    && keys(%$graphs)==2*$n && keys(%$variables)==2*$n;
my @sites=qw(siteSource siteOther siteUncertain unvisitedSites);
my @common=(qw(digest manifest parsed boundMethods nodes edges syntax diagnostics sourceInvocations),
    @sites,qw(decl_local decl_parameter decl_instance decl_static boundAccess unboundAccess));
my @edges=qw(edge_use edge_store edge_load edge_argument edge_return edge_receiver edge_unresolvedReceiver);
my @output=qw(gold retrieved mapped declared_targets target_expr values_targets receiver_targets
    deep_values_targets deep_receiver_targets deep_bothcall_targets hard_pool hard_targets pool unmatched);
my @obs=qw(anchors logMethods logs stack frameMethods frameCalls lines);
my @var=(qw(varSyntax mapped_syntax unbound ambiguous missing varUnbound_read varUnbound_write),
    map {("varAccess_".$_."_read","varAccess_".$_."_write")} qw(local parameter instance static));
my @flag=qw(any_label any_retrieved any_declared any_expr any_value any_object any_call any_hard hard_hits);
my @measure=(qw(reports declarations),@common[2..$#common],@edges,@obs,@var,@output,@flag);
my (%total,%pair);

for my $view (qw(prior all)) {
    my $table=index_by("$root/$view-audit.csv","issue");
    die "cases" unless keys(%$table)==$n;
    for my $k (sort keys %source) {
        my ($c,$r,$g,$s,$e,$v)=($content->{$k},$table->{$k},$graphs->{"$k/$view"},$source{$k},$elig->{$k},$variables->{"$k/$view"});
        my $f=$family{$s->{repo}} or die "project $k";
        die "manifest $k" unless exists $blobs->{$s->{repo}} && $c->{path_content_sha256}=~/^[a-f0-9]{64}$/
            && $c->{paths}==$s->{regular_java} && $s->{java_manifest_sha256} eq $c->{manifest}
            && $r->{built} && $r->{parsed}==$c->{paths} && $g->{manifest} eq $c->{manifest};
        for my $field (qw(repo parent tree)) {
            die "snapshot $k $field" unless $c->{$field} eq $s->{$field} && $c->{$field} eq $g->{$field};
        }
        for my $field (@common) {
            die "graph $k $field" unless $r->{$field} eq $g->{$field};
        }
        for my $field (qw(repo primary strict frame_gold clean gold retrieved)) {
            die "eligibility $k $field" unless $r->{$field} eq $e->{$field};
        }
        die "primary $k" unless $e->{primary}==($e->{clean} && $e->{strict} && !$e->{frame_gold} && $e->{scope} eq 'remote'?1:0);
        die "calls $k" unless $g->{sourceInvocations}==sum(@$r{@sites});
        die "edges $k" unless $r->{edges}==sum(map {$g->{$_}} grep {/^edge_/} keys %$g);
        die "candidates $k" unless $g->{methods}==$r->{declarations} && $r->{pool}==$r->{declarations}+$r->{unmatched};
        die "loss $k" unless $r->{hard_targets}<=$r->{retrieved} && $r->{hard_targets}<=$r->{receiver_targets}
            && $r->{target_expr}<=$r->{declared_targets} && $r->{mapped}<=$r->{gold}
            && $r->{values_targets}<=$r->{receiver_targets} && $r->{receiver_targets}<=$r->{deep_receiver_targets};
        my %var=check_variables($v,$r,$view);
        my $signature=join('/',@$r{@common,qw(declarations pool mapped unmatched)},@var{@var},@$g{@edges});
        if ($view eq 'prior') {
            $pair{$k}=$signature;
        } else {
            die "different graph $k" unless delete($pair{$k}) eq $signature;
        }
        my %counts=(%$r,%var,(map {$_=>$g->{$_}} @edges),reports=>1);
        @counts{@flag}=((map {$_>0?1:0} @$r{qw(gold retrieved declared_targets target_expr deep_values_targets
            deep_receiver_targets deep_bothcall_targets hard_targets)}),$r->{hard}>0 && $r->{hard}<=10?1:0);
        my @groups=($f,'all_reports');
        push @groups,'paired' if $f ne 'legacy';
        push @groups,$f.'_primary' if $e->{primary};
        for my $group (@groups) {
            for my $field (@measure) {
                die "value $k $field" unless $counts{$field}=~/^\d+$/;
                $total{"$view,$group"}{$field}+=$counts{$field};
            }
        }
    }
}
die "unpaired" if keys %pair;
print join(',',qw(view group),@measure),"\n";
for my $label (sort keys %total) {
    print join(',',$label,@{$total{$label}}{@measure}),"\n";
}
