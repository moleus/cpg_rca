use strict;
use warnings FATAL => 'all';
use FindBin;
use lib $FindBin::Bin;
use AtlasTables qw(rows index_by);
use List::Util qw(sum0);

my $wave = shift // 'thirteenth';
die 'wave' if @ARGV || $wave !~ /^(?:thirteenth|fourteenth|fifteenth|sixteenth|seventeenth)$/;
my $dir = "whole/results/$wave";
my $intake = index_by("results/$wave-census.csv",'issue');
my %audit = map { $_=>index_by("$dir/$_-audit.csv",'issue') } qw(prior all);
my $var = "$dir/variable-census";
my $graphs = index_by("$dir/graphs.csv",qw(issue view));
my $cases = index_by("$var/cases.csv",qw(issue view));
my $loops = index_by("$var/loops.csv",qw(issue view method));
my $paths = index_by("$var/paths.csv",qw(issue view method mode));
my $labels = index_by("$dir/targets.tsv.gz",qw(issue method));
my @vars = qw(local parameter static instance);
my @ops = qw(use store load argument return receiver unresolvedReceiver);
my %legal = (
    store => qr/^write (?:static|instance)$/,
    load => qr/^(?:static|instance) read$/,
    use => qr/^(?:write|local|parameter) read$/,
    argument => qr/^\w+ parameter$/,
    return => qr/^result call$/,
    receiver => qr/^\w+ call$/,
    unresolvedReceiver => qr/^\w+ call$/,
);
my %summary;
sub validate {
    my ($p,$key) = @_;
    my @edges = split / /, $p->{transfers};
    my @points = split / \| /, $p->{points};
    my $length = $p->{steps};
    die "$key length" unless $length == @points-1 && $length != 0 && @edges == ($length>0 ? $length : 0);
    my (%nodes,%counts,$prev,$name);
    for my $i (0..$#points) {
        my ($id,$type,$var) = $points[$i] =~ m{^(\d+)\@.+\.java:\d+/(\w+)/([^/]*)$};
        die "$key point $points[$i]" unless defined $id && !$nodes{$id}++;
        $counts{$type}++;
        if ($i) {
            my $op = $edges[$i-1];
            $counts{"edge/$op"}++;
            die "$key $op $prev $type" if $legal{$op} && "$prev $type" !~ $legal{$op};
            die "$key $op $name $var" if $op =~ /^(use|load|store)$/ && $name ne $var;
        }
        ($prev,$name) = ($type,$var);
    }
    for my $k (@ops) { die "$key $k" if $p->{$k} != ($counts{"edge/$k"} // 0) }
    for my $k (@vars) { die "$key $k" if $p->{$k} != ($counts{$k} // 0) }
    die "$key receiver" if $p->{mode} eq "values" && ($p->{receiver} || $p->{unresolvedReceiver});
}

sub inventory {
    my ($v,$g,$key) = @_;
    my ($syntax,$mapped,$access) = (0,0,0);
    for my $s (qw(local parameter field)) {
        my $n = $v->{"var_".$s."_syntax"};
        die "$key $s" unless $n == sum0(map { $v->{"var_".$s."_".$_} } qw(mapped unbound ambiguous missing));
        $syntax += $n;
        $mapped += $v->{"var_".$s."_mapped"};
    }
    die "$key syntax" unless $syntax == $v->{varSyntax} && !$v->{varRepeatedSyntax};
    for my $k (@vars,'other') {
        $mapped -= $v->{"varMapped_$k"};
        $access += $v->{"varAccess_".$k."_read"} + $v->{"varAccess_".$k."_write"};
        next if $k eq 'other';
        die "$key $k" unless $v->{"varMapped_$k"} + $v->{"varExtra_$k"} == $g->{"decl_$k"};
    }
    die "$key mapped" if $mapped;
    die "$key bound" unless $access == $g->{boundAccess};
    die "$key unbound" unless $v->{varUnbound_read}+$v->{varUnbound_write} == $g->{unboundAccess};
    for my $col (grep { /^var/ } keys %$v) {
        die "$key $col" unless $v->{$col} == ($g->{$col}//0);
    }
}

my $controls = index_by("$var/controls.csv",qw(case mode));
my %length = (local=>5,parameter=>5,static=>10,instance=>10,shadow=>-1);
for my $k (keys %length) {
    for my $mode (qw(values receiver)) {
        my $p = delete $controls->{"$k/$mode"};
        validate($p,$k);
        die $k unless $p->{steps} == $length{$k} && ($k eq 'shadow' || $p->{$k});
    }
}
die 'extra controls' if keys %$controls;
die 'cardinality' unless keys(%$graphs)==2*keys(%$intake);
die 'legacy cohort' if $wave eq 'thirteenth' && (keys(%$graphs)!=182 || keys(%$labels)!=235);
my %totals;
for my $view (qw(prior all)) {
    die $view unless keys(%{$audit{$view}}) == keys(%$intake);
    for my $q (keys %$intake) {
        my $g = $graphs->{"$q/$view"};
        my $c = $intake->{$q};
        die "$q/$view" unless $g && $g->{parent} eq $c->{parent} && $g->{manifest} eq $c->{java_manifest_sha256}
            && $g->{parsed} == $c->{regular_java} && $g->{tree} eq $c->{tree};
    }
}
for my $key (keys %$graphs) {
    my $c = delete $cases->{$key};
    die $key unless $c->{primary} == $audit{$c->{view}}{$c->{issue}}{primary};
    inventory($c,$graphs->{$key},$key);
    for my $group (qw(full primary)) {
        next if $group eq 'primary' && !$c->{primary};
        my $d = $summary{"$group,$c->{view}"};
        $summary{"$group,$c->{view}"} = $d = {} unless $d;
        $d->{reports}++;
        $d->{$_} += $c->{$_} for grep /^var/, keys %$c;
    }
}
for my $l (values %$labels) {
    my ($issue,$method) = @$l{qw(issue method)};
    my ($file,$lo,$hi) = $method =~ /^(.+):(\d+)-(\d+) /;
    die $method unless $file;
    for my $view (qw(prior all)) {
        my $key = "$issue/$view/$method";
        my $loop = delete $loops->{$key};
        my $primary = $loop->{primary};
        my $t = $totals{"$issue/$view"} //= {};
        ++$t->{gold};
        ++$t->{declared_targets} if $loop->{matches}==1;
        die "$key primary" unless $primary == $audit{$view}{$issue}{primary};
        die "$key loop" if $loop->{before}>0 && ($loop->{after}<=0 || $loop->{after}>$loop->{before});
        die "$key legacy loop" if $wave eq 'thirteenth' && ($loop->{matches} != 1 || $loop->{before} != $loop->{after});
        my $value;
        for my $mode (qw(values receiver)) {
            my $p = delete $paths->{"$key/$mode"};
            die "$key labels" unless $p->{primary} == $primary && $p->{matches} == $loop->{matches};
            die "$key nonunique" if $p->{matches} != 1 && $p->{steps}>0;
            die "$key depth" if $p->{steps}>24;
            if ($mode eq 'values') { $value = $p->{steps} }
            elsif ($value>0 && ($p->{steps}<0 || $p->{steps}>$value)) { die "$key receiver expansion" }
            ++$t->{"${mode}_targets"} if $p->{steps}>0;
            validate($p,$key);
            die "$key receiver" if $mode eq "receiver" && $p->{steps} != $loop->{before};
            if ($p->{steps}>0) {
                my ($line) = $p->{points} =~ m{^\d+\@\Q$file\E:(\d+)/};
                die "$key origin" unless $line && $line >= $lo && $line <= $hi;
            }
            for my $group (qw(full primary)) {
                next if $group eq 'primary' && !$primary;
                my $d = $summary{"$group,$view"};
                $d->{"$mode/targets"}++;
                next if $p->{steps}<0;
                $d->{"$mode/reached"}++;
                $d->{"$mode/$_"}++ for grep { $p->{$_} } (@vars,@ops);
            }
        }
    }
}
die 'extra entries' if keys(%$cases) || keys(%$loops) || keys(%$paths);
for my $key (keys %$graphs) {
    my $g = $graphs->{$key};
    my $r = $audit{$g->{view}}{$g->{issue}};
    for my $k (qw(gold declared_targets values_targets receiver_targets)) {
        die "$key $k" unless ($totals{$key}{$k} // 0) == $r->{$k};
    }
}
my @cols = (qw(reports varSyntax var_local_unbound var_parameter_unbound var_field_unbound),
    (map { ("varMapped_$_","varAccess_".$_."_read","varAccess_".$_."_write") } @vars),
    qw(varUnbound_read varUnbound_write));
for my $mode (qw(values receiver)) {
    push @cols, map { "$mode/$_" } (qw(targets reached),@vars,@ops);
}
print join(',',qw(group view),@cols),"\n";
for my $key (sort keys %summary) {
    print join(',',$key,map { $summary{$key}{$_} // 0 } @cols),"\n";
}
