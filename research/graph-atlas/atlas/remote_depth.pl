use strict;
use warnings FATAL => 'all';
use FindBin;
use lib $FindBin::Bin;
use AtlasTables qw(rows index_by);
use List::Util qw(min);
my $p=index_by('results/remote-panel.csv','issue');
my $base='whole/results/pm-frames';
my $stages=index_by("$base/stages.csv",qw(issue stage));
my $edits=index_by("$base/edits.csv",qw(issue id));
my %targets;
for my $e (values %$edits) {
    die $e->{issue} unless $e->{primary}==exists $p->{$e->{issue}};
    push @{$targets{$e->{issue}}},$e if $e->{primary};
}
my @columns=qw(wave issue repo outside gold added call_before call_after receiver_before receiver_after far_before far_after
    retrieved hard_targets initialized hard policy rank);
print join(',',@columns),"\n";
for my $r (rows("$base/cases.csv")) {
    my $k=$r->{issue};
    die $k unless $r->{primary}==exists $p->{$k};
    next unless $r->{primary};
    my $a=delete $p->{$k};
    my $labels=delete $targets{$k};
    die $k unless @$labels==$r->{keys} && @$labels==$a->{gold} && @$labels==$r->{declared} &&
        $a->{wave} eq $r->{wave} && !$r->{direct};
    my %out=(%$a,added=>$r->{added});
    for my $side (qw(before after)) {
        my $field=$side eq 'before' ? 'old_edits' : 'new_edits';
        for my $axis (qw(deep_bothcall deep_receiver)) {
            my $s=$stages->{"$k/$axis"};
            my @hit;
            for my $l (@$labels) {
                my $d=$l->{"${axis}_$side"};
                die $k unless $d=~/^(?:-1|[1-9]\d*)$/ && !$l->{"active_$side"};
                push @hit,$d if $d>0;
            }
            die "$k $axis" unless $s->{primary} && $s->{$field}==@hit;
            die "$k old" if $side eq 'before' && $a->{"${axis}_targets"}!=@hit;
            if ($axis eq 'deep_bothcall') {
                $out{"call_$side"}=@hit ? min(@hit) : -1;
                $out{"far_$side"}=0+(!@hit || min(@hit)>=3);
            } else {
                $out{"receiver_$side"}=scalar @hit;
            }
        }
    }
    print join(',',@out{@columns}),"\n";
}
die "missing" if keys %$p || keys %targets;
