use strict;
use warnings FATAL => 'all';
use FindBin;
use lib $FindBin::Bin;
use AtlasTables qw(rows index_by);
use List::Util qw(min sum0);

my $detail=@ARGV && shift eq 'details';
my $w='whole/results/twentieth';
my $graphs=index_by("$w/graphs.csv",qw(issue view));
my $receipts=index_by("$w/receipts.csv",qw(issue model));
my $cases=index_by("$w/evaluation/cases.csv",'issue');
my $roots=index_by('results/type-anchors.csv','issue');
my $old=index_by("$w/prior-audit.csv",'issue');
my $all=index_by("$w/all-audit.csv",'issue');
my (%ids,%labels,%groups);
die 'size' unless keys(%$graphs)==78 && keys(%$receipts)==78 && keys(%$cases)==39;
for my $e(rows("$w/evaluation/edits.csv")) {
    my $k=$e->{issue};
    die "$k label" unless $cases->{$k} && !$ids{$k,$e->{id}}++;
    push @{$labels{$k}},$e;
}
my @columns=qw(gold retrieved target_file declared_targets target_expr ambiguous_targets mapped
    prior_receiver receiver_targets hard_targets deep_bothcall_targets deep_receiver_targets
    both call_only data_only neither on_root root_data root_only promoted first_log first_frame stack_only registered_hit distant_hit);
my @identity=qw(issue repo audited panel scope);
print join(',',@identity,qw(roots location old_pool hard_pool pool priority registered distant),@columns),"\n" if $detail;
for my $k(sort keys %$cases){
    my $c=$cases->{$k};
    my $g=delete $graphs->{"$k/all"} or die $k;
    my $h=delete $graphs->{"$k/prior"} or die $k;
    my $r=delete $roots->{$k} or die $k;
    my $p=delete $old->{$k} or die $k;
    my $a=delete $all->{$k} or die $k;
    my @edits=@{$labels{$k}//[]};
    die "$k inventory" if grep {$_->{repo} ne $c->{repo}} ($g,$h,$a,$r,$p);
    die "$k mapping" unless $c->{mapped}==@edits && $c->{mapped}==$a->{mapped} && $p->{mapped}==$a->{mapped}
        && $a->{gold}==$c->{gold} && $a->{pool}==$c->{pool} && $c->{pool}==$g->{methods}+$a->{unmatched}
        && $p->{pool}==$a->{pool} && $g->{digest} eq $h->{digest};
    my %m=map {$_=>0} @columns;
    $m{$_}=$a->{$_} for qw(gold retrieved target_file declared_targets target_expr ambiguous_targets mapped receiver_targets hard_targets);
    $m{prior_receiver}=$p->{receiver_targets};
    my @active=grep {$_->{id}=~/^\d+$/} @edits;
    die "$k declarations" unless @active==$m{declared_targets};
    for my $e(@edits){
        my $call=$e->{deep_bothcall}>0;
        my $data=$e->{deep_receiver}>0;
        if ($e->{role}) {
            die "$k positive root distance" if $call;
            ++$m{on_root};
            ++$m{$data?'root_data':'root_only'};
        } else {
            ++$m{$call?($data?'both':'call_only'):($data?'data_only':'neither')};
        }
        ++$m{deep_bothcall_targets} if $call;
        ++$m{deep_receiver_targets} if $data;
        ++$m{promoted} if $e->{id}=~/^\d+$/ && $e->{production} && !$e->{role} && (!$call || $e->{deep_bothcall}>=3);
        for my $col(qw(first_log first_frame stack_only)) {++$m{$col} if $e->{$col}>0}
    }
    for my $path(qw(deep_bothcall deep_receiver)){
        my $shortest=min(grep {$_>0} map {$_->{$path}} @edits)//-1;
        die "$k path" unless $shortest==$c->{$path} && $m{$path.'_targets'}==$a->{$path.'_targets'};
    }
    my $panel=$c->{audited} && $c->{primary} && ($c->{deep_bothcall}<0 || $c->{deep_bothcall}>=3);
    die "$k panel" unless $c->{panel}==$panel;
    my $priority;
    for my $arm(qw(registered distant)){
        my $receipt=delete $receipts->{"$k/$arm"} or die $k;
        $priority//=$receipt->{priority};
        die "$k priority" unless $priority==$receipt->{priority} && $receipt->{pool}==$a->{pool}
            && $m{promoted}<=$priority && $receipt->{methods}==$g->{methods};
        my $rank=min(map {$_->{$arm}} @edits)//0;
        die "$k order" unless $rank==$c->{$arm} && $rank<=$c->{pool} && (!$rank)==(!@edits);
        $m{$arm.'_hit'}=($rank>0 && $rank<=10)?1:0;
        die "$k top" unless $m{$arm.'_hit'}==$c->{$arm.'_hit'};
    }
    my $roots=$r->{log_root}?($r->{stack_root}?'both':'log'):($r->{stack_root}?'stack':'none');
    my $location=!$m{gold}?'no_label':!$m{mapped}?'no_mapping':!$m{declared_targets}?'outside_graph':
        $m{on_root}?'has_root_label':
        !$m{deep_bothcall_targets} && !$m{deep_receiver_targets}?'no_path':
        !$m{deep_bothcall_targets}?'data_only':!$m{deep_receiver_targets}?'call_only':'call_and_data';
    print join(',',@$c{@identity},$roots,$location,@$a{qw(old_pool hard_pool pool)},$priority,
               @$c{qw(registered distant)},@m{@columns}),"\n" if $detail;
    my @tags=('all',$c->{audited}?'separate':'related',"roots_$roots","paths_$location");
    push @tags,'strict_separate' if $c->{audited} && $c->{primary};
    push @tags,'primary' if $panel;
    for my $tag(@tags){
        my $group=$groups{$tag}//={};
        ++$group->{reports};
        $group->{projects}{$c->{repo}}=1;
        $group->{$_}+=$m{$_} for @columns;
        for my $col(@columns){++$group->{'any_'.$col} if $m{$col}>0}
        ++$group->{lost_by_pruning} if $m{mapped} && !$m{hard_targets};
        ++$group->{recovered} if $m{mapped} && !$m{retrieved};
        ++$group->{unmapped} if $m{gold} && !$m{mapped};
        ++$group->{no_label} unless $m{gold};
    }
}
die 'join' if grep {keys %$_} ($old,$all,$graphs,$receipts,$roots);
die 'separate' unless $groups{separate}{reports}==28 && $groups{roots_none}{reports}==17;
exit 0 if $detail;
my @output=(@columns,(map {"any_$_"} @columns[0..$#columns-2]),qw(recovered lost_by_pruning unmapped no_label));
print join(',',qw(group reports projects),@output),"\n";
$groups{primary}//={};
for my $tag(sort keys %groups){
    my $g=$groups{$tag};
    print join(',',$tag,$g->{reports}//0,scalar(keys %{$g->{projects}//{}}),map {$g->{$_}//0} @output),"\n";
}
