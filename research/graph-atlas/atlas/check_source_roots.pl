use strict;
use warnings FATAL => 'all';
use FindBin;
use lib $FindBin::Bin;
use AtlasTables qw(rows index_by);
use List::Util qw(sum);

my $dir=shift // 'whole/results/source-roots';
my $ref='whole/results/eleventh';
my $copies=index_by('results/synapse-copies.csv','issue');
my $audit=index_by("$ref/all-audit.csv",'issue');
my $graphs=index_by("$ref/graphs.csv",qw(issue view));
my @m=qw(parsed methods boundMethods syntax diagnostics sourceInvocations siteSource siteOther
    siteUncertain unvisitedSites boundAccess unboundAccess nodes edges methodEdges decl_local
    decl_parameter decl_instance decl_static edge_argument edge_assign edge_load edge_store
    edge_use edge_return frameMethods frameCalls logMethods logs);
my @variants=qw(legacy coverage);
my @channels=qw(expr values receiver bothcall);
my @changes;
for my $label (qw(all edit)) {
    push @changes, $label.'_keys',$label.'_unique';
    for my $ch (@channels) {
        push @changes,map {join('_',$label,$ch,$_)} qw(kept lost gained neither);
    }
}
my @columns=(qw(reports groups),map {my $v=$_; map {$v.'_'.$_} @m} qw(joined split));
push @columns,@changes;
my (%totals,%matching,%compiler);
for my $v (@variants) {
    my $delta=index_by("$dir/$v-changes.csv",'issue');
    my %parts;
    for my $p (rows("$dir/$v-graphs.csv")) {
        my ($k,$view,$group)=@$p{qw(issue view group)};
        die "unknown $k $view" unless $copies->{$k} && $view=~/^(joined|split)$/;
        die "bad $k $view $group" if exists $parts{$k}{$view}{$group};
        die "shape $k" unless $p->{paths}=~/^[a-f0-9]{64}$/ && $p->{graph}=~/^[a-f0-9]{64}$/;
        die "negative $k" if grep { !/^\d+$/ } @$p{@m};
        die "sites $k" unless $p->{sourceInvocations}==sum(@$p{qw(siteSource siteOther siteUncertain unvisitedSites)});
        die "bound $k" if $p->{boundMethods}>$p->{methods};
        $parts{$k}{$view}{$group}=$p;
    }
    for my $k (sort keys %$copies) {
        my $a=$audit->{$k};
        my $d=delete $delta->{$k};
        my $g=$graphs->{"$k/all"};
        my $p=$parts{$k};
        die "missing $k" unless $d && $p && $a && $g;
        die "identity $k" unless $d->{manifest} eq $g->{manifest} && $d->{roots} eq $g->{roots_sha256}
            && $d->{primary}==$a->{primary} && $d->{edit_keys}==$a->{gold} && $d->{edit_unique}==$a->{declared_targets};
        die "compiler $k" unless ($compiler{$v}//=$d->{compiler}) eq $d->{compiler};
        die "group $k" unless keys(%{$p->{joined}})==1 && $p->{joined}{whole}
            && keys(%{$p->{split}})==$d->{groups} && $p->{split}{main}{parsed}==$copies->{$k}{other};
        my $row={reports=>1,groups=>$d->{groups}};
        my @identity=(@$d{qw(inventory manifest roots groups all_keys all_unique edit_keys edit_unique)});
        for my $view (qw(joined split)) {
            my $parts=$p->{$view};
            for my $name (sort keys %$parts) {
                push @identity,$view,$name,@{$parts->{$name}}{qw(paths parsed methods sourceInvocations)};
            }
            for my $f (@m) {
                my $n=sum(map {$_->{$f}} values %$parts);
                $row->{$view.'_'.$f}=$n;
                if ($v eq 'legacy' && $view eq 'joined') {
                    die "historical $k $f" unless $n==(length($g->{$f}) ? $g->{$f}:0);
                }
            }
            die "coverage $k" unless $row->{$view.'_parsed'}==$a->{parsed}
                && $row->{$view.'_methods'}==$a->{declarations}
                && $row->{$view.'_sourceInvocations'}==$a->{sourceInvocations};
        }
        die "inventory $k" unless ($matching{$k}//=join('|',@identity)) eq join('|',@identity);
        die "identity digest $k" if $v eq 'legacy' && $p->{joined}{whole}{graph} ne $a->{digest};
        die "invalid count $k" if grep { !/^\d+$/ } @$d{@changes};
        @$row{@changes}=@$d{@changes};
        for my $ch (@channels) {
            for my $label (qw(all edit)) {
                my $prefix=join('_',$label,$ch,'');
                my @c=map {$d->{$prefix.$_}} qw(kept gained lost neither);
                die "pairs $k" unless sum(@c)==$d->{$label.'_unique'} && $d->{$label.'_unique'}<=$d->{$label.'_keys'};
                if ($label eq 'edit' && $v eq 'legacy') {
                    my $expected=$ch eq 'expr'?'target_expr':$ch.'_targets';
                    die "historical $k $ch" unless $c[0]+$c[2]==$a->{$expected};
                }
            }
        }
        for my $group ('all',($a->{primary}?'primary':()),($k eq 'SYNAPSE-1015'?$k:())) {
            $totals{$v}{$group}{$_}+=$row->{$_} for @columns;
        }
    }
    die "cases $v" if keys(%$delta) || $totals{$v}{all}{reports}!=32 || $totals{$v}{primary}{reports}!=5;
}
die 'same compiler' if $compiler{legacy} eq $compiler{coverage};
print join(',',qw(compiler group),@columns),"\n";
for my $v (@variants) {
    for my $group (qw(all primary SYNAPSE-1015)) {
        print join(',',$v,$group,@{$totals{$v}{$group}}{@columns}),"\n";
    }
}
