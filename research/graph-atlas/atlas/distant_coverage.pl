use strict;
use warnings FATAL => 'all';
use FindBin;
use lib $FindBin::Bin;
use AtlasTables qw(rows index_by);
use VariableAudit qw(check_variables);
use List::Util qw(sum);

my $d=index_by("results/strict-depth.csv","issue");
my $roots=index_by("results/root-effect.csv","issue");
my @decl=qw(local parameter instance static);
my @miss=qw(unbound ambiguous missing);
my @sites=qw(siteSource siteOther siteUncertain unvisitedSites);
my @graph=(qw(parsed declarations boundMethods nodes edges syntax diagnostics sourceInvocations),@sites,
    (map {"decl_$_"} @decl),qw(boundAccess unboundAccess));
my @out=qw(gold retrieved mapped target_expr values_targets receiver_targets deep_values_targets deep_receiver_targets
    deep_bothcall_targets hard_targets);
my @extra=qw(methodEdges edge_use edge_store edge_load edge_argument edge_return edge_receiver edge_unresolvedReceiver);
my @acc=map {("varAccess_".$_."_read","varAccess_".$_."_write")} @decl;
my @inspect=(qw(varSyntax mapped_syntax),@miss,@acc,qw(varUnbound_read varUnbound_write));
my @probes=qw(has_values has_receiver has_deep_values has_deep_receiver has_call has_hard);
my @names=(qw(reports),@graph,@extra,@out,@probes,qw(syntax_reports),@inspect);
my %sets;

for my $w (qw(ninth tenth eleventh twelfth thirteenth fourteenth fifteenth sixteenth)) {
    my $base="whole/results/$w";
    my $src=index_by("results/$w-census.csv","issue");
    my $graphs=index_by("$base/graphs.csv",qw(issue view));
    my $detailed=$w=~/^(thirteenth|fourteenth|fifteenth|sixteenth)$/;
    my $var=$detailed ? index_by("$base/variable-census/cases.csv",qw(issue view)) : {};
    for my $r (rows("$base/all-audit.csv")) {
        my $k=$r->{issue};
        next unless exists $d->{$k} && $d->{$k}{wave} eq $w;
        my $e=delete $d->{$k};
        my $before=delete $roots->{$k};
        my $g=$graphs->{"$k/all"};
        my $s=$src->{$k};
        die "missing $k" unless $g && $s && $before && $r->{built} && $r->{repo} eq $e->{repo};
        for my $f (qw(parent tree repo)) {
            die "snapshot $k $f" unless $g->{$f} eq $s->{$f};
        }
        die "identity $k" unless $s->{regular_java}==$r->{parsed} && $g->{methods}==$r->{declarations}
            && $g->{manifest} eq $s->{java_manifest_sha256} && $g->{manifest} eq $before->{manifest};
        for my $f (qw(digest manifest),grep {$_ ne 'declarations'} @graph) {
            die "graph $k $f" unless $r->{$f} eq $g->{$f};
        }
        die "edges $k" unless $g->{edges}==sum(map {$g->{$_}} grep {/^edge_/} keys %$g)
            && $g->{sourceInvocations}==sum(@$g{@sites});
        die "targets $k" unless $e->{gold}==$r->{gold} && $r->{gold}==$r->{mapped}
            && $r->{gold}==$r->{declared_targets} && $r->{values_targets}<=$r->{receiver_targets}
            && $r->{deep_values_targets}<=$r->{deep_receiver_targets} && $r->{receiver_targets}<=$r->{deep_receiver_targets}
            && $r->{hard_targets}<=$r->{receiver_targets} && $r->{hard_targets}<=$r->{retrieved};
        my %data=(%$r,(map {$_=>$g->{$_}} @extra),reports=>1,syntax_reports=>$detailed?1:0);
        @data{@probes}=map {$_>0?1:0} @$r{qw(values_targets receiver_targets deep_values_targets deep_receiver_targets deep_bothcall_targets hard_targets)};
        if ($detailed) {
            %data=(%data,check_variables($var->{"$k/all"},$r));
        }
        my @groups=('history',$e->{group});
        if ($e->{group} ne 'near') {
            push @groups,'remote','remote_'.$e->{overlap},'remote_'.$w,($detailed?'remote_detail':'remote_early');
        }
        for my $group (@groups) {
            for my $col (@names) {
                die "value $k $col" unless exists $data{$col} || grep {$_ eq $col} @inspect;
                $sets{$group}{$col}+=$data{$col}//0;
            }
        }
    }
}
die "unpaired" if keys(%$roots) || keys(%$d);
print join(',',"group",@names),"\n";
for my $group (sort keys %sets) {
    my $set=$sets{$group};
    @$set{@inspect}=('')x@inspect unless $set->{syntax_reports};
    print join(',',$group,@$set{@names}),"\n";
}
