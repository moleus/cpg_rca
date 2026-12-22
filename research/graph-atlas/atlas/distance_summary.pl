use strict;
use warnings FATAL => 'all';
use FindBin;
use lib $FindBin::Bin;
use AtlasTables qw(rows index_by);
use List::Util qw(min sum);
my $out='whole/results/distance-transfer';
my $prior='whole/results/pm-transfer';
my @arms=qw(base eligible remote connected unreached protected layers shuffled data_first writer argument distinct distinct_data distinct_remote);
my @profiles=map {"size_$_"} qw(called reached flow views location file registered initialized);
my $inventory=index_by("$prior/inventory.csv",'issue');
my $known=index_by("$prior/evaluation/edits.csv",qw(issue model id));
my $depth=index_by("$prior/depth.csv",qw(issue id));
my $base=index_by("$prior/scores.csv",qw(issue model arm));
my $reports=index_by('results/strict-depth.csv','issue');
my $receipts=index_by("$out/receipts.csv",qw(issue model arm));
my $cases=index_by("$out/cases.csv",qw(issue model));
my $edits=index_by("$out/edits.csv",qw(issue model id));
die "size" unless keys(%$receipts)==6384 && keys(%$inventory)==228 && keys(%$edits)==2054
    && keys(%$reports)==228 && keys(%$cases)==456;
my $offset=0;
for my $s (sort {$a->{offset}<=>$b->{offset}} values %$receipts) {
    die "offset" unless $s->{offset}==$offset;
    $offset+=4*$s->{pool};
    die "digest" if grep {!/^[a-f0-9]{64}$/} @$s{qw(scores ranks classes distance order)};
    die "counts" unless $s->{top}<=10 && $s->{entered}<=$s->{top} && $s->{remote_top}<=$s->{top}
        && $s->{remote}<=$s->{eligible} && $s->{eligible}<=$s->{methods} && $s->{methods}<=$s->{pool}
        && $s->{reachable}<=$s->{remote} && $s->{data}<=$s->{remote}
        && $s->{arguments}<=$s->{writers} && $s->{writers}<=$s->{remote};
}
my (%by,%same,%groups);
for my $key (keys %$edits) {
    my $e=$edits->{$key};
    my $ref=delete $known->{$key} or die "unknown $key";
    my $k=$e->{issue};
    my $i=$inventory->{$k};
    my $d=$depth->{"$k/$e->{id}"};
    die "identity $key" unless $ref->{base}==$e->{base} && $ref->{wave} eq $e->{wave}
        && $e->{depth}==$d->{deep_bothcall} && $e->{data}==($d->{deep_receiver}>0)
        && $e->{supply}<=$e->{store} && $e->{id}>0 && $e->{id}<=$i->{methods};
    die "range $key" if grep { !/^[1-9]\d*$/ || $_>$i->{pool} } @$e{@arms,@profiles};
    die "flag $key" if grep {!/^[01]$/} @$e{qw(is_eligible data store supply)};
    my @n=@$e{@profiles};
    die "classes $key" if (grep {$n[$_]>$n[$_-1]} 1..5) || $n[6]>$n[3] || $n[7]>$n[3];
    my $sig=join '/',@$e{qw(depth is_eligible data store supply),@profiles};
    die "profile $key" unless ($same{"$k/$e->{id}"} //= $sig) eq $sig;
    push @{$by{$k}{$e->{model}}},$e;
}
die "edits" if keys(%$known) || keys(%same)!=1027;

sub paired {
    my ($delta)=@_;
    my %ways=(0=>1);
    for my $d (values %$delta) {
        next unless $d;
        my %next;
        for my $n (keys %ways) {
            $next{$n+$d}+=$ways{$n};
            $next{$n-$d}+=$ways{$n};
        }
        %ways=%next;
    }
    my $tail=abs sum values %$delta;
    return sprintf('%.10g',(sum map {$ways{$_}} grep {abs($_)>=$tail} keys %ways)/(sum values %ways));
}

for my $k (sort keys %$reports) {
    my $r=$reports->{$k};
    my $i=$inventory->{$k};
    my $stable;
    my @g=('history',$r->{group});
    push @g,'all_disjoint' if $r->{overlap} eq 'disjoint';
    push @g,'remote','remote_'.$r->{overlap},'by_'.$r->{family} unless $r->{group} eq 'near';
    for my $m (qw(registered initialized)) {
        my $c=$cases->{"$k/$m"};
        my $list=$by{$k}{$m};
        die "check $k" unless $c->{wave} eq $r->{wave} && $c->{repo} eq $r->{repo} && $c->{keys}==@$list
            && $c->{keys}==$r->{gold} && $c->{base}==$r->{$m} && $c->{overlap}==($r->{overlap} eq 'shared');
        my $possible=grep {$_->{is_eligible} && ($_->{depth}<0 || $_->{depth}>=3)} @$list;
        for my $name (@arms,@profiles) {
            my $best=min map {$_->{$name}} @$list;
            die "minimum $k/$m/$name" unless $best==$c->{$name};
            my $s=$receipts->{"$k/$m/$name"};
            my $bound=$name=~/^size_/;
            unless ($bound) {
                my $meta=join '/',@$s{qw(distance classes reachable remote data writers arguments)};
                die "unstable $k" unless ($stable //= $meta) eq $meta;
                die "identity $k" if grep {$s->{$_} ne $i->{$_}} qw(wave pool methods eligible order);
                if ($name eq 'base') {
                    my $b=$base->{"$k/$m/base"};
                    die "base $k" if $s->{ranks} ne $b->{ranks} || $s->{top}!=$b->{top10} || $s->{entered};
                }
                die "empty $k" if $best<=10 && !$s->{top};
                die "gain $k" if $best<=10 && $c->{base}>10 && !$s->{entered};
            }
            my $hit=0+($best<=10);
            my $diff=$hit-($c->{base}<=10);
            for my $g (@g) {
                my $a=($groups{$g}{$m}{$name}//={});
                $a->{delta}{$r->{repo}}+=$diff;
                $a->{n}++;
                $a->{possible}+=!!$possible;
                $a->{single}+=($best==1);
                $a->{hits}+=$hit;
                $a->{wins}+=($diff>0);
                $a->{losses}+=($diff<0);
                $a->{at100}+=($best<=100);
                $a->{entered}+=$s->{entered} unless $bound;
                push @{$a->{ranks}},$best;
            }
        }
    }
}
print join(',',qw(group model metric projects reports need eligible_remote singleton_or_first top10 top100 threshold gains losses entered project_p)),"\n";
for my $g (sort keys %groups) {
    for my $m (qw(registered initialized)) {
        for my $name (@arms,@profiles) {
            my $x=$groups{$g}{$m}{$name};
            my $need=int((4*$x->{n}+4)/5);
            my @r=sort {$a<=>$b} @{$x->{ranks}};
            my @paired=$name=~/^size_/ ? ('') x 4 : (@$x{qw(wins losses entered)},paired($x->{delta}));
            print join(',',$g,$m,$name,scalar keys(%{$x->{delta}}),$x->{n},$need,
                @$x{qw(possible single hits at100)},$r[$need-1],@paired),"\n";
        }
    }
}
