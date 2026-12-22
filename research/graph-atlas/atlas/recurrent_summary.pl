use strict;
use warnings FATAL => 'all';
use FindBin;
use lib $FindBin::Bin;
use AtlasTables qw(rows index_by);
use List::Util qw(min sum);
my $dest='whole/results/recurrent-transfer';
my $prev='whole/results/distance-transfer';
my $prior=index_by('results/distance-paired.csv','issue');
my $reports=index_by('results/strict-depth.csv','issue');
my $inventory=index_by('whole/results/pm-transfer/inventory.csv','issue');
my $sealed=index_by("$prev/receipts.csv",qw(issue model arm));
my $receipts=index_by("$dest/receipts.csv",qw(issue model arm));
my $old=index_by("$prev/edits.csv",qw(issue model id));
my $edits=index_by("$dest/edits.csv",qw(issue model id));
my $cases=index_by("$dest/cases.csv",qw(issue model));
my @arms=qw(base penalty reward rare_data combined shuffled remote remote_penalty);
my @models=qw(registered initialized);
my (%size,%groups,%by,%stable);
die "counts" unless keys(%$receipts)==3648 && keys(%$reports)==228 && keys(%$edits)==2054
    && keys(%$cases)==456 && keys(%$prior)==228 && keys(%$inventory)==228;
$size{$_->{repo}}++ for values %$reports;
die "projects" unless keys(%size)==46 && (grep {$_==1} values %size)==14;
my $offset=0;
for my $s (sort {$a->{offset}<=>$b->{offset}} values %$receipts) {
    my $k=$s->{issue};
    my $i=$inventory->{$k};
    my $r=$reports->{$k};
    die "offset $k" unless $s->{offset}==$offset;
    $offset+=4*$s->{pool};
    die "digest" if grep {!/^[a-f0-9]{64}$/} @$s{qw(features scores ranks order)};
    die "order" if grep {$s->{$_} ne $i->{$_}} qw(pool wave order);
    die "counts $k" unless $s->{repo} eq $r->{repo} && $s->{reports}==$size{$r->{repo}}
        && $s->{rare}<=$s->{paired} && $s->{rare}<=$i->{eligible} && $s->{paired}<=$s->{pool}
        && $s->{entered}<=$s->{top} && $s->{top}<=10;
    my $name=$s->{arm};
    my $ref=$name=~/^remote/?'remote':'base';
    my $orig=$sealed->{"$k/$s->{model}/$ref"};
    if ($name eq $ref || $s->{reports}==1) {
        die "reference $k $name" if grep {$s->{$_} ne $orig->{$_}} qw(ranks top entered);
    }
    die "singleton" if $s->{reports}==1 && ($s->{paired} || $s->{rare});
}
die "bytes" unless $offset==4*16*3_159_772;
for my $key (keys %$edits) {
    my $e=$edits->{$key};
    my $k=$e->{issue};
    my $o=delete $old->{$key} or die "extra $key";
    die "label $key" if grep {$e->{$_} ne $o->{$_}} qw(wave base remote);
    die "rank $key" if grep {!/^[1-9]\d*$/ || $_>$inventory->{$k}{pool}} @$e{@arms};
    my $rare=$e->{peers}>0 && $o->{is_eligible} && $o->{data} && !$e->{routes};
    die "feature $key" unless $e->{peers}<$size{$reports->{$k}{repo}}
        && $e->{routes}<=$e->{peers} && $e->{rare}==$rare && $e->{exposure}<=90909
        && (!$e->{peers})==(!$e->{exposure});
    my $sig=join '/',@$e{qw(peers routes rare)};
    die "peer mismatch $key" unless ($stable{"$k/$e->{id}"} //= $sig) eq $sig;
    push @{$by{$k}{$e->{model}}},$e;
}
die "missing" if keys(%$old) || keys(%stable)!=1027;

sub flip {
    my ($delta)=@_;
    my %ways=(0=>1);
    my $obs=abs(sum values %$delta);
    for my $d (grep {$_} values %$delta) {
        my %next;
        for my $n (keys %ways) {
            $next{$n+$d}+=$ways{$n};
            $next{$n-$d}+=$ways{$n};
        }
        %ways=%next;
    }
    return sprintf('%.10g',(sum map {$ways{$_}} grep {abs($_)>=$obs} keys %ways)/(sum values %ways));
}

my $details=@ARGV && shift eq 'details';
print join(',',qw(issue repo group family overlap reports base penalty reward rare_data combined shuffled remote remote_penalty earlier all_orders)),"\n" if $details;
for my $k (sort keys %$reports) {
    my $r=$reports->{$k};
    my $repo=$r->{repo};
    my @g=('history',$r->{group},$size{$repo}==1?'singleton':'peers');
    push @g,'all_disjoint' if $r->{overlap} eq 'disjoint';
    push @g,'remote','remote_'.$r->{overlap},'by_'.$r->{family} unless $r->{group} eq 'near';
    my $before=$prior->{$k}{all_orders};
    my $oracle=$before;
    my $common;
    for my $m (@models) {
        my $c=$cases->{"$k/$m"};
        my $list=$by{$k}{$m};
        die "report $k" unless $c->{wave} eq $r->{wave} && $c->{repo} eq $repo && $c->{keys}==@$list
            && $c->{keys}==$r->{gold} && $c->{base}==$r->{$m} && $c->{overlap}==($r->{overlap} eq 'shared');
        my $features;
        for my $arm (@arms) {
            my $s=$receipts->{"$k/$m/$arm"};
            my $best=min map {$_->{$arm}} @$list;
            die "minimum $k" unless $best==$c->{$arm};
            die "feature $k" unless ($features //= $s->{features}) eq $s->{features};
            my $signature=join '/',@$s{qw(rare paired)};
            die "common $k" unless ($common //= $signature) eq $signature;
            die "empty $k" if $best<=10 && !$s->{top};
            die "entry $k" if $best<=10 && $c->{base}>10 && !$s->{entered};
            $oracle=min($oracle,$best);
            my $ref=$arm eq 'remote_penalty'?'remote':'base';
            my $hit=0+($best<=10);
            my $diff=$hit-($c->{$ref}<=10);
            for my $g (@g) {
                my $a=($groups{$g}{$m}{$arm}//={});
                $a->{delta}{$repo}+=$diff;
                $a->{top1}+=($best==1);
                $a->{top10}+=$hit;
                $a->{top100}+=($best<=100);
                $a->{gains}+=($diff>0);
                $a->{losses}+=($diff<0);
                $a->{moved}+=($c->{$ref}!=$best);
                push @{$a->{ranks}},$best;
            }
        }
    }
    for my $g (@g) {
        my $a=($groups{$g}{all}{oracle}//={});
        $a->{delta}{$repo}+=($oracle<=10 && $before>10);
        $a->{top1}+=($oracle==1);
        $a->{top10}+=($oracle<=10);
        $a->{top100}+=($oracle<=100);
        $a->{gains}+=($oracle<=10 && $before>10);
        $a->{losses}=0;
        $a->{moved}+=($before!=$oracle);
        push @{$a->{ranks}},$oracle;
    }
    print join(',',$k,@$r{qw(repo group family overlap)},$size{$repo},@{$cases->{"$k/registered"}}{@arms},$before,$oracle),"\n" if $details;
}
exit if $details;
print join(',',qw(group model metric reference projects reports need top1 top10 top100 threshold gains losses moved project_p)),"\n";
for my $g (sort keys %groups) {
    for my $m (@models,'all') {
        for my $arm ($m eq 'all'?('oracle'):@arms) {
            my $x=$groups{$g}{$m}{$arm};
            my @r=sort {$a<=>$b} @{$x->{ranks}};
            my $need=int((4*@r+4)/5);
            my $ref=$arm eq 'oracle'?'earlier':$arm eq 'remote_penalty'?'remote':'base';
            print join(',',$g,$m,$arm,$ref,scalar keys(%{$x->{delta}}),scalar @r,$need,
                @$x{qw(top1 top10 top100)},$r[$need-1],@$x{qw(gains losses moved)},
                $arm eq 'oracle'?'':flip($x->{delta})),"\n";
        }
    }
}
