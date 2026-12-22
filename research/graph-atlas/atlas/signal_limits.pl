use strict;
use warnings FATAL => 'all';
use FindBin;
use lib $FindBin::Bin;
use AtlasTables qw(rows index_by);
use List::Util qw(min);
my $prior=index_by('results/bonus-ceiling.csv',qw(issue model));
my $old=index_by('whole/results/line-transfer/edits.csv',qw(issue model id));
my %groups=(''=>'development',0=>'disjoint',1=>'shared');
my @steps=qw(eligible call data either joint positive either_positive half either_half full);
print join(',',qw(wave issue repo overlap model gold rank final base hit),@steps,qw(reason)),"\n";
for my $panel (qw(dev transfer)) {
    my $root="whole/results/pm-$panel";
    my $scores=index_by("$root/scores.csv",qw(issue model arm));
    my $signals=index_by("$root/evaluation/signals.csv",qw(issue id));
    my $edits=index_by("$root/evaluation/edits.csv",qw(issue model id));
    my $cases=index_by("$root/evaluation/cases.csv",qw(issue model view));
    my %by;
    for my $e (values %$edits) {
        push @{$by{$e->{issue}}{$e->{model}}},$e;
    }
    for my $k (sort keys %by) {
        for my $m (qw(registered initialized)) {
            my $c=delete $cases->{"$k/$m/all"};
            my $s=$scores->{"$k/$m/base"};
            my $e=delete $by{$k}{$m};
            die "missing $k" unless $c && $s && $e && $c->{keys}==@$e && $s->{scores}=~/^[a-f0-9]{64}$/;
            my $b=min map { $_->{base} } @$e;
            my $f=min map { $_->{agreement} } @$e;
            my $t=$s->{ahead}+$s->{tied};
            die "rank $k" unless $b==$c->{base} && $f==$c->{agreement} && $s->{ahead}<10 && $t>=10;
            my $group=$groups{$c->{overlap}};
            die "group $k" if ($panel eq "dev") != ($group eq "development");
            my $historical=$c->{wave} ne "eighteenth";
            if ($historical) {
                my $p=delete $prior->{"$k/$m"};
                die "prior $k" unless $p && $p->{cutoff_rank}==$t && $p->{rank}==$b
                  && $p->{overlap} eq $group && $p->{wave} eq $c->{wave} && $p->{repo} eq $c->{repo}
                  && $p->{gold}==@$e;
            }
            my %has=map {$_=>0} @steps;
            for my $r (@$e) {
                my $id=$r->{id};
                my $a=$signals->{"$k/$id"};
                die "signal $k $id" unless $a && $a->{wave} eq $c->{wave} && $r->{role} eq $a->{role};
                delete $signals->{"$k/$id"} if $m eq "initialized";
                my $rank=$r->{base};
                if ($historical) {
                    my $x=delete $old->{"$k/$m/$id"};
                    die "target $k $id" unless $x && $x->{base}==$rank && $x->{role} eq $r->{role};
                }
                my $ok=$a->{declared} && $a->{production} && !$a->{root_role};
                for my $ch (qw(exact wide call)) {
                    my $reach=$a->{$ch."_reached"};
                    my $pos=$a->{$ch."_q"}>0;
                    die "reach $k $id $ch" if ($pos && !$reach) || $reach!=($a->{$ch."_strongest"}>0)
                      || $a->{$ch."_usable"}!=($ok && $pos);
                }
                next unless $ok;
                my $call=$a->{call_reached};
                my $data=$a->{exact_reached} || $a->{wide_reached};
                my $usable=$a->{exact_usable} || $a->{wide_usable};
                my $both=$usable && $a->{call_usable};
                my $either=$usable || $a->{call_usable};
                die "joint $k $id" if $both!=$a->{agreement_usable} || $usable!=$a->{data_usable};
                my $delta=($rank-$t)*11;
                my $scale=($rank+10)*($t+10);
                my $half=$scale>=2*$delta;
                my @pass=(1,$call,$data,$call||$data,$call&&$data,$both,$either,
                    $half&&$both,$half&&$either,$scale>=$delta&&$both);
                $has{$steps[$_]}++ for grep {$pass[$_]} 0..$#steps;
            }
            my $base=0+($b<=10);
            my $hit=0+($f<=10);
            die "impossible $k" if $hit && !$base && !$has{half};
            my $why=$base ? ($hit?'retained':'lost') : $hit?'gained'
                : !$has{eligible}?'ineligible' : !$has{either}?'neither'
                : !$has{data}?'call_only' : !$has{call}?'data_only' : !$has{joint}?'separate'
                : !$has{positive}?'zero' : !$has{half}?'weight':'ordering';
            print join(',',@$c{qw(wave issue repo)},$group,$m,$c->{keys},$b,$f,$base,$hit,
                @has{@steps},$why),"\n";
        }
        die "models $k" if keys %{$by{$k}};
    }
    die "extras" if keys(%$signals) || grep {$_->{view} eq "all"} values %$cases;
}
die "unmatched" if keys(%$prior) || keys(%$old);
