use strict;
use warnings FATAL => 'all';
use FindBin;
use lib $FindBin::Bin;
use AtlasTables qw(rows index_by);
use List::Util qw(min);

my $dir = 'whole/results';
my ($base,$full) = map { index_by("$dir/$_/cases.csv",'issue') } qw(coverage full-roots);
my ($old,$new) = map { index_by("$dir/$_/targets.csv",qw(issue method)) } qw(coverage full-roots);
my @variants = qw(values receiver wide log exact calls backcall bothcall deep_values deep_receiver deep_bothcall);
die 'size' unless keys(%$base)==271 && keys(%$full)==271 && keys(%$new)==972 && keys(%$old)==972;
my %edits;
for my $key (keys %$old) {
    my ($x,$y) = ($old->{$key},$new->{$key});
    for my $field (qw(matches expr in_tree prior)) {
        die "$key $field" unless $x->{$field} == $y->{$field};
    }
    die "$key role" if ($x->{role} & $y->{role}) != $x->{role};
    push @{$edits{$y->{issue}}},$key;
    for my $mode (@variants) {
        next if $y->{role} || $x->{$mode}<=0;
        die "$key $mode" unless $y->{$mode}>0 && $y->{$mode}<=$x->{$mode};
    }
}
my %groups;
for my $q (keys %$base) {
    my ($a,$b) = ($base->{$q},$full->{$q});
    for my $field (qw(parent fix digest parsed nodes edges methods sourceInvocations boundAccess unboundAccess gold)) {
        die "$q $field" unless $a->{$field} eq $b->{$field};
    }
    die "$q gold" unless @{$edits{$q}} == $a->{gold};
    my @sets = ('intake');
    push @sets,'strict' if $b->{strict};
    push @sets,'trace_free' if $b->{trace_strict};
    push @sets,'new_entry' if !$a->{logMethods} && !$a->{frameMethods} && ($b->{logMethods} || $b->{frameMethods});
    for my $arm (qw(base full)) {
        my ($c,$t) = $arm eq "base" ? ($a,$old) : ($b,$new);
        my %outcome=(reports=>1,empty=>!($c->{logMethods} || $c->{frameMethods}),direct=>0,optimistic=>0,through=>0);
        my @off = grep { !$t->{$_}{role} } @{$edits{$q}};
        $outcome{direct} = @off < $c->{gold};
        for my $mode (@variants) {
            my @d = grep { $_>0 } map { $t->{$_}{$mode} } @off;
            my ($n,$best,$before,$through) = map { $c->{$mode."_".$_} } qw(targets best before through);
            die "$q $mode $arm" unless @d==$n && (@d ? min(@d) : -1)==$best;
            die "$q $mode rank" if @d && $through <= $before;
            $outcome{$mode} = @d>0;
            $outcome{optimistic} ||= @d && $before < 10;
            $outcome{through} ||= @d && $through <= 10;
        }
        for my $group (@sets) {
            $groups{"$group,$arm"}{$_}+=$outcome{$_} for keys %outcome;
        }
    }
}
my @columns = (qw(reports empty direct),@variants,qw(optimistic through));
print join(',',qw(group arm),@columns),"\n";
for my $k (sort keys %groups) {
    print join(',',$k,@{$groups{$k}}{@columns}),"\n";
}
my $logger = index_by("$dir/logger/cases.csv",qw(issue view arm));
die 'logger' unless keys %$logger == 712;
for my $view (qw(prior all)) {
    my $ref = index_by("$dir/twelfth/$view-audit.csv",'issue');
    die "$view count" unless keys(%$ref)==178;
    for my $q (keys %$ref) {
        my ($x,$y) = map { $logger->{"$q/$view/$_"} } qw(off on);
        for my $col (qw(parsed digest pool mapped initialized distance stored supplied)) {
            die "$q $view $col" unless $x->{$col} eq $ref->{$q}{$col};
        }
        for my $col (qw(initialized distance stored supplied)) {
            my @hit = map { $_->{$col}>0 && $_->{$col}<=10 ? 1:0 } ($x,$y);
            die "$q $col" unless $hit[0]==$hit[1];
        }
    }
}
