use strict;
use warnings FATAL => 'all';
use FindBin;
use lib $FindBin::Bin;
use AtlasTables qw(rows index_by);
my $f=index_by('results/target-families.csv','issue');
my @steps=qw(reports seeded reached owners nonzero eligible_reached eligible_positive max_positive
    no_input no_owner no_candidate all_zero partially_zero no_max);
my @totals=qw(seeds owners nonzero eligible_reached eligible_positive max_positive);
my %stats;
for my $panel (qw(dev transfer)) {
    my $root="whole/results/pm-$panel";
    my $cases=index_by("$root/inventory.csv",'issue');
    my $rows=index_by("$root/channels.csv",qw(issue channel));
    for my $k (sort keys %$cases) {
        my $a=delete $f->{$k};
        my $c=$cases->{$k};
        my @sets=($c->{wave});
        if ($panel eq "transfer") {
            die "transfer $k" unless $a && $a->{wave} eq $c->{wave};
            push @sets,"transfer",$a->{overlap};
        } else {
            die "development $k" if $a;
        }
        for my $id (qw(exact wide call)) {
            my $r=delete $rows->{"$k/$id"} or die "missing channel $k $id";
            my ($n,$m,$e,$p,$l)=@$r{qw(owners nonzero eligible_reached eligible_positive max_positive)};
            die "stage $k $id" unless $r->{wave} eq $c->{wave} && $n==$r->{max_owners}
                && $r->{reached}==$r->{max_reached} && $r->{seeds}<=$r->{reached}
                && $n<=$r->{reached} && $r->{zero}+$m==$n && $n<=$c->{methods}
                && $e<=$n && $e<=$c->{eligible} && $p<=$e && $p<=$m && $l<=$e
                && !!$r->{seeds}==!!$r->{reached} && !!$m==!!$r->{units};
            my %stage=(%$r,reports=>1,seeded=>$r->{seeds},no_input=>!$r->{seeds},no_owner=>$r->{seeds}&&!$n,
                no_candidate=>$n&&!$e,all_zero=>$e&&!$p,partially_zero=>$p&&$p<$e,no_max=>$e&&!$l);
            for my $g (@sets) {
                my $s=$stats{$g}{$id}||={};
                $s->{$_}+=!!$stage{$_} for @steps;
                $s->{"total_$_"}+=$r->{$_} for @totals;
            }
        }
    }
    die "extras" if keys %$rows;
}
die "reports" if keys %$f;
my @names=(@steps,map {"total_$_"} @totals);
print join(',',qw(group channel),@names),"\n";
for my $g (sort keys %stats) {
    for my $id (qw(exact wide call)) {
        my $s=$stats{$g}{$id};
        die "partition $g $id" unless $s->{reports}==$s->{no_input}+$s->{no_owner}
            +$s->{no_candidate}+$s->{all_zero}+$s->{eligible_positive};
        print join(',',$g,$id,@$s{@names}),"\n";
    }
}
