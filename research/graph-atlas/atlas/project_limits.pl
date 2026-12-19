use strict;
use warnings;
use List::Util qw(max);
my %gate;
my %groups;
my @modes = qw(log values receiver wide calls backcall bothcall);
my @extra = qw(values receiver bothcall log exact deep_values deep_receiver deep_bothcall stack_only first_frame first_log first_both raw_exact raw_methods prod_walk balanced);
sub read_table {
    my ($path,$visit) = @_;
    open my $h,'<',$path or die "$path $!";
    my $header=<$h> // die "empty file $path";
    chomp($header);
    my @cols=split /,/,$header;
    my %cols;
    die "duplicate field $path" if grep { $cols{$_}++ } @cols;
    while (<$h>) {
        chomp;
        die "unexpected quoting $path" if /"/;
        my @v=split /,/,$_,-1;
        die "row width $path" if @v != @cols;
        my %r;
        @r{@cols}=@v;
        $visit->(\%r);
    }
    close $h or die $!;
}
sub median {
    my @v = sort {$a <=> $b} @_;
    return ($v[int($#v/2)]+$v[int(@v/2)])/2;
}
sub hit { return $_[0] > 0 && $_[0] <= 10 }
my $input=shift or die "expected stage table and ranks\n";
read_table($input,sub {
    my ($r)=@_;
    my $k=$r->{issue};
    die $k if exists $gate{$k};
    $gate{$k}=$r;
});
my (%seen,%extended);
my $detail = shift or die "expected extended eighth ranks\n";
read_table($detail,sub {
    my ($r)=@_;
    my ($k,$m)=@{$r}{qw(issue model)};
    die "extra $k $m" unless exists $gate{$k} && $gate{$k}{dataset} eq "eighth" &&
        (grep { $m eq $_ } @extra) && !exists $extended{$k}{$m};
    $extended{$k}{$m}=$r;
});
die "missing ranks" unless @ARGV;
for my $file (@ARGV) {
    read_table($file,sub {
        my ($r)=@_;
        return unless $r->{scope} eq 'all';
        my $k=$r->{issue};
        my $g=$gate{$k};
        die "stage $k" if !$g || !$g->{verified} || $seen{$k}++ || $g->{repo} ne $r->{repo} ||
            $r->{pool} != $g->{pool} || $g->{initialized} != $r->{baseline} || $g->{gold_mapped} != $r->{gold_mapped};
        die "cohort $k" if $r->{cohort} ne ($g->{dataset} eq 'eighth' ? 'new' : 'past');
        for my $field (qw(gold eligible eligible_mapped mapped_pool receiver_pool receiver_eligible)) {
            die "ledger $k $field" unless $g->{$field} == $r->{$field};
        }
        die "empty pool $k" unless $r->{pool} > 0;
        my @tag=('all',$r->{cohort},'project/'.$r->{repo});
        push @tag,'peer_disjoint' if $g->{dataset} =~ /^(fifth|sixth|seventh|eighth)$/;
        push @tag,'minus_repairs' unless $k eq 'MNG-8469' || $k eq 'TIKA-4739';
        my $prior=hit($r->{baseline});
        for my $mode (@modes, $r->{cohort} eq 'new' ? (map { "extra/$_" } @extra) : ()) {
            my @groups=@tag;
            my @counts;
            my $rank=$r->{$mode};
            if ($mode =~ s{^extra/}{}) {
                my $x=$extended{$k}{$mode} or die "extra missing $k $mode";
                die "wrong extra $k" if $x->{repo} ne $r->{repo} || $x->{baseline} != $r->{baseline};
                @counts=@{$x}{qw(pool eligible reachable targets)};
                $rank=$x->{rank};
                if (exists $r->{$mode}) {
                    my @original=map { $r->{$mode."_".$_} } qw(pool eligible methods targets);
                    die "replay $k $mode" if $rank != $r->{$mode} || "@counts" ne "@original";
                }
                @groups=('extra');
            } else {
                @counts=map { $r->{$mode."_".$_} } qw(pool eligible methods targets);
            }
            die "missing $mode" if grep { !defined || !/^\d+$/ } @counts;
            my ($p,$e,$m,$t) = @counts;
            die "invalid partitions $k" unless $p <= $r->{mapped_pool} && $e <= $p &&
                $e <= $t && $e <= $r->{eligible_mapped} && $t <= $r->{gold_mapped} &&
                $t <= $m && $p <= $m && $m <= $g->{methods};
            die "rank $k" unless $rank =~ /^\d+$/ && ($rank>0) == ($r->{eligible}>0) &&
                $rank <= $r->{pool} && ($prior || !hit($rank) || $e);
            for my $tag (@groups) {
                my $a=($groups{$tag}{$mode} //= {});
                $a->{repos}{$r->{repo}}=1;
                $a->{n}++;
                $a->{pool}+=$r->{pool};
                $a->{pool_path}+=$p;
                $a->{methods}+=$g->{methods};
                $a->{methods_path}+=$m;
                $a->{gold}+=$r->{gold};
                $a->{gold_path}+=$t;
                $a->{eligible_path}+=$e;
                $a->{reached}+=($t > 0);
                $a->{in_pool}+=($e > 0);
                $a->{prior}+=!!$prior;
                $a->{soft}+=!!hit($rank);
                $a->{gains}+=(!$prior && hit($rank));
                $a->{losses}+=($prior && !hit($rank));
                $a->{unsupported}+=($prior && !$e);
                $a->{cap_pool}+=!!($prior || $e);
                $a->{cap_all}+=!!($prior || $t);
                push @{$a->{ratio}},$p/$r->{pool};
            }
        }
    });
}
die "unaccounted cases" if !keys(%seen) || grep { !!$seen{$_} != !!$gate{$_}{verified} } keys %gate;
die "unaccounted extras" if grep { !$seen{$_} } keys %extended;
my @order=qw(n pool pool_path methods methods_path gold gold_path eligible_path reached in_pool prior soft gains losses unsupported cap_pool cap_all);
print join(',',qw(group mode projects),@order,qw(need gap_pool gap_all median_pool_fraction_est)),"\n";
for my $tag (sort keys %groups) {
    for my $mode ($tag eq 'extra' ? @extra : @modes) {
        my $a=$groups{$tag}{$mode};
        my $need=int((4*$a->{n}+4)/5);
        die "$tag $mode" unless $a->{prior}+$a->{gains}-$a->{losses} == $a->{soft}
            && $a->{cap_pool} == $a->{in_pool}+$a->{unsupported} && $a->{cap_all} <= $a->{n};
        print join(',', $tag,$mode,scalar(keys %{$a->{repos}}),@{$a}{@order},$need,
                   max(0,$need-$a->{cap_pool}), max(0,$need-$a->{cap_all}),
                   sprintf("%.8f",median(@{$a->{ratio}}))),"\n";
    }
}
