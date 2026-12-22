use strict;
use warnings FATAL => 'all';
use FindBin;
use lib $FindBin::Bin;
use AtlasTables qw(rows index_by);
use List::Util qw(min sum);
my $r="whole/results";
my @arms=qw(base half full direct source call contrast);
my (%groups,%delta);
my $family=index_by('results/target-families.csv','issue');

sub diff_test {
    my ($totals)=@_;
    my %ways=(0=>1);
    for my $delta (values %$totals) {
        next unless $delta;
        my %next;
        for my $n (keys %ways) {
            $next{$n+$delta}+=$ways{$n};
            $next{$n-$delta}+=$ways{$n};
        }
        %ways=%next;
    }
    my $tail=abs sum values %$totals;
    return (sum map {$ways{$_}} grep {abs($_)>=$tail} keys %ways)/(sum values %ways);
}
for my $panel (qw(dev transfer)) {
    my $path="$r/contrast-$panel";
    my $ref="$r/pm-$panel";
    my $inv=index_by("$ref/inventory.csv","issue");
    my $checks=index_by("$ref/scores.csv",qw(issue model arm));
    my $known=index_by("$ref/evaluation/edits.csv",qw(issue model id));
    my $old=index_by("$ref/evaluation/cases.csv",qw(issue model view));
    my $scores=index_by("$path/receipts.csv",qw(issue model arm));
    my $cases=index_by("$path/cases.csv",qw(issue model view));
    my $edits=index_by("$path/edits.csv",qw(issue model id));
    my $offset=0;
    for my $s (sort {$a->{offset}<=>$b->{offset}} values %$scores) {
        die "offset" unless $offset==$s->{offset};
        $offset+=4*$s->{pool};
        die "sha" if grep {!/^[a-f0-9]{64}$/} @$s{qw(scores ranks)};
    }
    my %by;
    for my $key (keys %$edits) {
        my $e=$edits->{$key};
        my $x=delete $known->{$key};
        die "edit $key" unless $x && $e->{base}==$x->{base} && $e->{half}==$x->{agreement}
            && $e->{role} eq $x->{role} && $e->{repo} eq $x->{repo} && $e->{wave} eq $x->{wave};
        push @{$by{$e->{issue}}{$e->{model}}},$e;
    }
    die "edits" if keys %$known;
    for my $k (sort keys %$inv) {
        my $i=$inv->{$k};
        my $f=delete $family->{$k};
        die "split $k" if !!$f!=($panel eq 'transfer');
        for my $m (qw(registered initialized)) {
            my $e=delete $by{$k}{$m};
            die "labels" unless $e && @$e;
            my (%receipt,%chosen);
            for my $name (@arms) {
                my $s=delete $scores->{"$k/$m/$name"} or die "missing $k $m $name";
                die "pool $k" unless $s->{pool}==$i->{pool} && $s->{methods}==$i->{methods}
                    && $i->{wave} eq $s->{wave} && $s->{entered}<=$s->{top10} && $s->{top10}<=10;
                $receipt{$name}=$s;
                if ($name eq 'base' || $name eq 'half') {
                    my $refname=$name eq 'base'?'base':'agreement';
                    die "historical rank" unless $s->{ranks} eq $checks->{"$k/$m/$refname"}{ranks};
                }
                my @ids=split ' ',$s->{chosen};
                die "nomination" if @ids>2 || grep {!/^\d+$/ || $_<1 || $_>$s->{methods}} @ids;
                $chosen{$name}={map {$_=>1} @ids};
                die "duplicate" if @ids!=keys %{$chosen{$name}};
                die "entries" if $name!~/^(?:full|half)$/ && $s->{entered}>@ids;
                for my $l (@$e) {
                    my $b=$l->{base};
                    my $v=$l->{$name};
                    die "rank $k" unless $v>0 && $v<=$s->{pool};
                    next if $name eq 'full' || $name eq 'half';
                    if ($chosen{$name}{$l->{id}}) {
                        die "move $k" if $v>@ids || $v>$b;
                    } else {
                        die "shift $k $name" if $v<$b || $v>$b+@ids;
                    }
                }
            }
            my %union=(%{$chosen{source}},%{$chosen{call}});
            die "union $k" unless join(" ",sort keys %union) eq join(" ",sort keys %{$chosen{contrast}})
                && keys(%{$chosen{source}})<=1 && keys(%{$chosen{call}})<=1;
            for my $view ($i->{wave} eq 'seventeenth'?qw(all behavior):'all') {
                my $c=delete $cases->{"$k/$m/$view"};
                my $x=delete $old->{"$k/$m/$view"};
                my @labels=grep {$view eq 'all'|| $_->{role} eq $view} @$e;
                die "case $k" unless $c && $x && @labels==$c->{keys} && @labels==$x->{keys}
                    && $c->{wave} eq $i->{wave} && $c->{repo} eq $x->{repo}
                    && $c->{overlap} eq $x->{overlap} && $c->{base}==$x->{base} && $c->{half}==$x->{agreement};
                my @sets=($view eq "all"?$c->{wave}:$view);
                if ($f) {
                    die "family $k" unless $f->{repo} eq $c->{repo} && $f->{gold}==@labels
                        && ($m eq "initialized" || $f->{registered}==$c->{base})
                        && $f->{overlap} eq ($c->{overlap}?"shared":"disjoint");
                    push @sets,"transfer",$f->{overlap},"family_".$f->{family};
                }
                for my $arm (@arms) {
                    my $best=@labels ? min(map {$_->{$arm}} @labels) : 0;
                    die "minimum $k" unless $best==$c->{$arm};
                    my $was=0+($c->{base}>0 && $c->{base}<=10);
                    my $hit=0+($best>0 && $best<=10);
                    my $chosen=grep {$chosen{$arm}{$_->{id}}} @labels;
                    die "winner $k" if $chosen && !$hit;
                    for my $set (@sets) {
                        my $s=$groups{$set}{$m}{$arm}||={};
                        $s->{n}++;
                        $s->{top1}+=($best==1);
                        $s->{top3}+=($best>0 && $best<=3);
                        $s->{top10}+=$hit;
                        $s->{wins}+=($hit&&!$was);
                        $s->{losses}+=($was&&!$hit);
                        $s->{with_selection}+=!!keys(%{$chosen{$arm}});
                        $s->{with_entry}+=!!$receipt{$arm}{entered};
                        $s->{selected_edit}+=!!$chosen;
                        $s->{mrr30}+=($best>0 && $best<=30 ? 1/$best : 0);
                        $delta{$set}{$m}{$arm}{$c->{repo}}+=$hit-$was;
                    }
                }
            }
        }
        die "models" if keys %{$by{$k}};
        delete $by{$k};
    }
    die "extras" if keys(%by) || keys(%$cases) || keys(%$old) || keys(%$scores);
}
die "groups" if keys %$family;
my @fields=qw(n top1 top3 top10 wins losses with_selection with_entry selected_edit);
print join(',',qw(group model arm),@fields,qw(projects mrr30 p_project)),"\n";
for my $set (sort keys %groups) {
    for my $m (qw(registered initialized)) {
        for my $name (@arms) {
            my $s=$groups{$set}{$m}{$name};
            my $d=$delta{$set}{$m}{$name};
            print join(',',$set,$m,$name,@$s{@fields},scalar keys(%$d),sprintf("%.9f",$s->{mrr30}/$s->{n}),
                sprintf("%.9f",diff_test($d))),"\n";
        }
    }
}
