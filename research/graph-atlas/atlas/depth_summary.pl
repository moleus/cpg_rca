use strict;
use warnings FATAL => 'all';
use FindBin;
use lib $FindBin::Bin;
use AtlasTables qw(rows index_by);
use List::Util qw(sum);
my $roots=index_by("results/root-effect.csv","issue");
my %sets;
for my $s (rows("results/strict-depth.csv")) {
    my $k=$s->{issue};
    my $v=delete $roots->{$k};
    die "graph $k" unless $v && $s->{group} eq $v->{group} && $s->{repo} eq $v->{repo}
        && $s->{gold}==$v->{gold} && $s->{gold}==$v->{mapped} && $s->{gold}==$v->{declared_targets}
        && $s->{retrieved}==$v->{retrieved} && $s->{expr}==$v->{target_expr}
        && ($s->{nearest}>0)==!!$v->{deep_bothcall_targets} && ($s->{receiver}>0)==!!$v->{deep_receiver_targets}
        && $s->{hard_hit}==($v->{hard}>0 && $v->{hard}<=10);
    my $far=$s->{group} ne 'near';
    my $hit=$s->{registered}<=10;
    my @g=('history',$s->{group});
    push @g,('remote','remote_'.$s->{overlap},'by_'.$s->{family}) if $far;
    for my $set (@g) {
        my $a=($sets{$set}//={});
        $a->{n}++;
        $a->{projects}{$s->{repo}}=1;
        $a->{$_}+=$v->{$_} for qw(parsed pool unmatched gold retrieved target_expr mapped hard_targets);
        $a->{any_retrieved}+=!!$v->{retrieved};
        $a->{any_expr}+=!!$v->{target_expr};
        $a->{retained}+=!!$v->{hard_targets};
        $a->{hard}+=$s->{hard_hit};
        $a->{lost_to_filter}+=($hit&&!$v->{hard_targets});
        $a->{$_}+=($s->{$_}>0) for qw(receiver consistent);
        $a->{$_}+=($s->{$_}<=10) for qw(initialized registered agreement contrast first43 both86);
        $a->{"cap_$_"}+=($hit||$s->{$_}>0) for qw(consistent receiver joint positive half);
        $a->{wins}+=(!$hit&&$s->{agreement}<=10);
        $a->{losses}+=($hit&&$s->{agreement}>10);
        $a->{at100}+=($s->{both86}<=100);
        push @{$a->{ranks}},$s->{both86};
    }
}
die "extra" if keys %$roots;
my @fields=qw(n parsed pool unmatched gold retrieved target_expr mapped hard_targets any_retrieved any_expr
    retained hard lost_to_filter receiver consistent initialized registered agreement wins losses contrast
    cap_consistent cap_receiver cap_joint cap_positive cap_half first43 both86 at100);
print join(',',qw(group projects need minimum_width),@fields),"\n";
for my $g (sort keys %sets) {
    my $s=$sets{$g};
    my $need=int((4*$s->{n}+4)/5);
    my @r=sort {$a<=>$b} @{$s->{ranks}};
    print join(',',$g,scalar keys(%{$s->{projects}}),$need,$r[$need-1],@$s{@fields}),"\n";
}
