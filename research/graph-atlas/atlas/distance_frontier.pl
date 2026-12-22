use strict;
use warnings FATAL => 'all';
use FindBin;
use lib $FindBin::Bin;
use AtlasTables qw(rows index_by);
use List::Util qw(min);
my $d='whole/results/distance-transfer';
my $ranks=index_by("$d/cases.csv",qw(issue model));
my $old=index_by('results/strict-depth.csv','issue');
my @arms=qw(base eligible remote connected unreached protected layers shuffled data_first writer argument distinct distinct_data distinct_remote);
my %groups;
my $details=@ARGV && shift eq 'details';
print join(',',qw(issue repo group overlap family base promoted old86 earlier_best new_orders all_orders selected)),"\n" if $details;
for my $k (sort keys %$old) {
    my $b=$old->{$k};
    my $reg=$ranks->{"$k/registered"};
    my $init=$ranks->{"$k/initialized"};
    die "labels" unless $reg->{base}==$b->{registered} && $init->{base}==$b->{initialized};
    my @g=('history',$b->{group});
    push @g,'all_disjoint' if $b->{overlap} eq 'disjoint';
    push @g,'remote','remote_'.$b->{overlap} unless $b->{group} eq 'near';
    my $least=min(@$reg{@arms},@$init{@arms});
    my $best=min($least,$b->{both86});
    my @picked;
    for my $m ($reg,$init) {
        push @picked,map {"$m->{model}/$_"} grep {$m->{$_}==$least} @arms;
    }
    if ($details) {
        print join(',',$k,@$b{qw(repo group overlap family)},@$reg{qw(base remote)},0+($b->{both86}<=10),
            $b->{both86},$least,$best,join(' ',@picked)),"\n";
        next;
    }
    for my $g (@g) {
        my $a=($groups{$g}//={});
        $a->{n}++;
        $a->{old}+=($b->{both86}<=10);
        $a->{distance}+=($least<=10);
        $a->{union}+=($best<=10);
        $a->{top100}+=($best<=100);
        $a->{added}+=($best<=10 && $b->{both86}>10);
        $a->{both}+=($reg->{base}<=10 && $reg->{remote}<=10);
        $a->{either}+=($reg->{base}<=10 || $reg->{remote}<=10);
        $a->{flips}+=($reg->{base}<=10)!=($reg->{remote}<=10);
        push @{$a->{rank}},$best;
    }
}
exit if $details;
print join(',',qw(group reports need earlier now union added top100 threshold both either flips)),"\n";
for my $g (sort keys %groups) {
    my $t=$groups{$g};
    my $need=int((4*$t->{n}+4)/5);
    my @best=sort {$a<=>$b} @{$t->{rank}};
    die $g unless $t->{old}+$t->{added}==$t->{union} && $t->{both}+$t->{flips}==$t->{either};
    print join(',',$g,$t->{n},$need,@$t{qw(old distance union added top100)},$best[$need-1],@$t{qw(both either flips)}),"\n";
}
