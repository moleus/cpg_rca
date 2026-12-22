use strict;
use warnings FATAL => 'all';
use FindBin;
use lib $FindBin::Bin;
use AtlasTables qw(rows index_by);
use List::Util qw(sum);

my @waves=qw(ninth tenth eleventh twelfth thirteenth fourteenth fifteenth sixteenth seventeenth eighteenth nineteenth twentieth twentyfirst);
my @basic=qw(parsed methods boundMethods decl_local decl_parameter decl_instance decl_static boundAccess unboundAccess edge_use edge_load edge_store);
my @scope=qw(local parameter instance static);
my @access=map {("varAccess_".$_."_read","varAccess_".$_."_write")} @scope;
my @detail=(qw(varSyntax varUnbound_read varUnbound_write),@access);
my (%seen,%totals,%evidence);

for my $w (@waves) {
    my $g=index_by("whole/results/$w/graphs.csv",qw(issue view));
    for my $key (sort grep {m{/all$}} keys %$g) {
        my $a=delete $g->{$key};
        my $k=$a->{issue};
        my $p=delete $g->{"$k/prior"} or die $k;
        die 'key' if $seen{$k}++;
        my $extra=exists $a->{varSyntax};
        my @fields=(@basic,$extra ? @detail : ());
        for my $f (qw(parent repo tree digest manifest),@fields) {
            die "drift $k $f" unless $p->{$f} eq $a->{$f};
        }
        die 'value' if grep {$_!~/^\d+$/} @$a{@fields};
        if ($extra) {
            die 'reads' unless $a->{edge_load}==$a->{varAccess_instance_read}+$a->{varAccess_static_read};
            die 'writes' unless $a->{edge_store}==$a->{varAccess_instance_write}+$a->{varAccess_static_write};
            die 'access' unless $a->{unboundAccess}==$a->{varUnbound_read}+$a->{varUnbound_write}
                && $a->{boundAccess}==sum(@$a{@access});
            for my $kind (@scope) {
                die 'binding' unless $a->{"decl_$kind"}==($a->{"varMapped_$kind"}//0)+($a->{"varExtra_$kind"}//0);
            }
        }
        for my $group ($w,'all',$extra ? 'detailed' : 'legacy') {
            my $r=$totals{$group}//={};
            $r->{n}++;
            $r->{$_}+=$a->{$_} for @fields;
            for my $kind (@scope) {
                $r->{"with_$kind"}+=($a->{"decl_$kind"}>0);
            }
        }
        $evidence{$k}=$a->{digest};
    }
    die 'graph inventory' if keys %$g;
}
die 'pool' unless keys(%seen)==1964 && $totals{detailed}{n}==1078;
if (@ARGV==0) {
    my @cols=('n',@basic,(map {"with_$_"} @scope),@detail);
    print join(',','group',@cols),"\n";
    for my $name ('all','legacy','detailed',@waves) {
        my $row=$totals{$name};
        print join(',',$name,map {($name eq 'all' && /^var/) ? '' : $row->{$_}//''} @cols),"\n";
    }
    exit;
}
die 'usage: variables74.pl [paths]' unless @ARGV==1 && shift eq 'paths';

my @cuts=qw(full local parameter instance static localsAndParams fields variables);
my @parts=qw(n absent survives needsLocalGroup needsFieldGroup needsBoth alternatives localLoss parameterLoss instanceLoss staticLoss lossOnMiss);
my %stats;
sub classify {
    my ($group,$unit,$rows,$hit)=@_;
    my %reached;
    for my $mode (@cuts) {
        $reached{$mode}=grep {$_->{$mode}>0} @$rows;
    }
    my $r=$stats{$group}{$unit}//={};
    $r->{n}++;
    if (!$reached{full}) { $r->{absent}++; return }
    if ($reached{variables}) { $r->{survives}++; return }
    my $left=!$reached{localsAndParams};
    my $right=!$reached{fields};
    $r->{needsBoth}+=$left && $right;
    $r->{needsLocalGroup}+=$left && !$right;
    $r->{needsFieldGroup}+=!$left && $right;
    $r->{alternatives}+=!$left && !$right;
    $r->{lossOnMiss}+=!$hit;
    $r->{$_.'Loss'}+=!$reached{$_} for @scope;
}
for my $w (qw(nineteenth twentieth twentyfirst)) {
    my $base="whole/results/cuts43/$w";
    my $graph=index_by("$base/graphs.csv",'issue');
    my $original=index_by("whole/results/$w/evaluation/edits.csv",qw(issue id));
    my %edits;
    for my $e (rows("$base/edits.csv")) {
        my $k=$e->{issue};
        my $r=delete $original->{"$k/$e->{id}"} or die 'edit';
        die "reference $k" unless $e->{full}==$r->{deep_receiver} && $e->{registered}==$r->{registered}
            && $e->{role}==$r->{role} && $e->{bound}==1;
        die 'distance' if grep {$_!=-1 && $_<=0} @$e{@cuts};
        for my $edge ([full=>@scope],[local=>'localsAndParams'],[parameter=>'localsAndParams'],
                      [static=>'fields'],[instance=>'fields'],[fields=>'variables'],[localsAndParams=>'variables']) {
            my ($parent,@removed)=@$edge;
            die 'nonmonotonic' if grep {$e->{$_}>0 && ($e->{$parent}<0 || $e->{$_}<$e->{$parent})} @removed;
        }
        push @{$edits{$k}},$e;
    }
    for my $r (rows("$base/cases.csv")) {
        my $k=$r->{issue};
        my $f=delete $graph->{$k} or die 'case';
        my $items=delete $edits{$k}//[];
        die 'digest' unless $f->{graph} eq $evidence{$k};
        die 'counts' unless @$items==$r->{edits} && $r->{reached}==grep {$_->{full}>0} @$items;
        my @groups=('all',$w);
        push @groups,'difficult' if $r->{difficult};
        for my $g (@groups) {
            classify($g,'report',$items,$r->{hit});
            for my $e (@$items) {
                classify($g,'edit',[$e],$e->{registered}>0 && $e->{registered}<=10);
            }
        }
    }
    die 'residual' if keys %$original || keys %$graph || keys %edits;
}
print join(',',qw(group unit),@parts),"\n";
for my $g (sort keys %stats) {
    for my $unit (qw(report edit)) {
        my $s=$stats{$g}{$unit};
        die 'partition' unless $s->{n}==sum(map {$s->{$_}//0} @parts[1..6]);
        print join(',',$g,$unit,map {$s->{$_}//0} @parts),"\n";
    }
}
