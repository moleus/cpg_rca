use strict;
use warnings FATAL => 'all';
use FindBin;
use lib $FindBin::Bin;
use AtlasTables qw(rows index_by);
use List::Util qw(min);
my $wave=shift // 'seventeenth';
die "unsupported intake" if @ARGV || $wave !~ /^(seventeenth|eighteenth|nineteenth)$/;
my $root="whole/results/$wave";
my $cases=index_by("$root/evaluation/cases.csv",'issue');
if ($wave eq 'nineteenth') {
    die "panel" unless keys(%$cases)==70;
    $cases={map {$_->{issue}=>$_} grep {$_->{primary}} values %$cases};
    die "primary" unless keys(%$cases)==8;
}
my $paths=index_by("$root/variable-census/paths.csv",qw(issue method view mode));
my (%scores,%wanted,%hits);
for my $t (rows("$root/targets.tsv.gz")) {
    my ($k,$m)=@$t{qw(issue method)};
    next unless $cases->{$k};
    die $k if $wanted{$k}{$m}++;
}
open my $h,'-|','xz','-T1','-dc',"$root/methods.tsv.xz" or die $!;
chomp(my $head=<$h>);
my @cols=split /\t/,$head;
while (<$h>) {
    my ($q)=split /\t/,$_,2;
    next unless $cases->{$q};
    chomp;
    my %r;
    @r{@cols}=split /\t/,$_,-1;
    my $m=$r{method};
    my $s=$r{prior_score} || 0;
    push @{$scores{$q}},$s;
    next unless $wanted{$q}{$m};
    die "$q repeated" if $hits{$q}{$m};
    $hits{$q}{$m}=\%r;
}
close $h or die $?;
my @dist=qw(all_values all_receiver all_deep_values all_deep_receiver all_raw_exact all_raw_methods);
print join(',',qw(issue id method retrieved prior_rank tie),@dist),"\n";
for my $q (sort keys %$cases) {
    my $c=$cases->{$q};
    my @s=@{$scores{$q}};
    die $q unless @s==$c->{pool} && keys(%{$hits{$q}})==$c->{gold};
    my (@ranks,$retrieved);
    for my $m (sort keys %{$wanted{$q}}) {
        my $r=$hits{$q}{$m};
        my $v=$r->{prior_score} || 0;
        my $rank=grep {$_>=$v} @s;
        my $tie=grep {$_==$v} @s;
        push @ranks,$rank;
        my $old=0+!!length($r->{prior_score});
        $retrieved+=$old;
        for my $mode (qw(values receiver)) {
            my $p=$paths->{"$q/$m/all/$mode"};
            die "$q $m" unless $p->{matches}==1 && $p->{steps}==$r->{"all_$mode"};
        }
        print join(',',$q,$r->{id},$m,$old,$rank,$tie,@$r{@dist}),"\n";
    }
    die "$q initialization" unless min(@ranks)==$c->{initialized} && $retrieved==$c->{retrieved};
}
