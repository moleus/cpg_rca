use strict;
use warnings FATAL => 'all';
use FindBin;
use lib $FindBin::Bin;
use AtlasTables qw(rows index_by);
use List::Util qw(min);
my $root="whole/results/line-transfer";
my $audit=index_by("results/line-ceiling-cases.csv",'issue');
my $receipts=index_by("$root/receipts.csv",qw(issue model arm));
my $cases=index_by("$root/cases.csv",qw(issue model view));
my $edits=index_by("$root/edits.csv",qw(issue model id));
my %by;
push @{$by{$_->{issue}}{$_->{model}}},$_ for values %$edits;
my %groups=(''=>'development',0=>'disjoint',1=>'shared');
print join(',',qw(wave issue repo overlap model gold rank cutoff_rank call_targets hit
    quarter half full half_call full_call unlimited_call half_second half_fifth half_tenth)),"\n";
for my $k (sort keys %$audit) {
    my $a=$audit->{$k};
    for my $model (qw(registered initialized)) {
        my $c=delete $cases->{"$k/$model/all"};
        my $r=delete $receipts->{"$k/$model/base"};
        my $e=delete $by{$k}{$model};
        die "missing $k" unless $c && $r && $e && $r->{status} eq 'ok' && $r->{scores}=~/^[a-f0-9]{64}$/;
        die "identity $k" unless $c->{wave} eq $a->{wave} && $r->{wave} eq $a->{wave}
          && $c->{repo} eq $a->{repo} && $groups{$c->{overlap}} eq $a->{overlap}
          && $c->{keys}==$a->{gold} && @$e==$c->{keys} && $c->{pool}>=10;
        die "rank $k" if grep {$_->{pool}!=$c->{pool} || $_->{wave} ne $c->{wave}
          || $_->{base}<1 || $_->{base}>$c->{pool}} @$e;
        my $best=min map {$_->{base}} @$e;
        my $t=$r->{ahead}+$r->{tied};
        die "tie $k" unless $r->{ahead}>=0 && $r->{ahead}<10 && $t>=10 && $t<=$c->{pool}
          && $best==$c->{base} && ($best<=$r->{ahead} || $best>=$t);
        die "initial $k" if $model eq 'initialized' && $best!=$a->{initialized};
        my $hit=0+($best<=10);
        my $calls=$a->{deep_bothcall_targets};
        my @possible;
        for my $pair ([1,4,1],[1,2,1],[1,1,1],[1,2,2],[1,2,5],[1,2,10]) {
            my ($p,$q,$place)=@$pair;
            my $delta=$p*(10+$best)*(10+$t)-$q*(10+$place)*($best-$t);
            push @possible,0+($hit || $delta>=0);
        }
        my ($quarter,$half,$full,@others)=@possible;
        my @reach=map {0+($hit || $calls && $_)} ($half,$full,1);
        print join(',',@$a{qw(wave issue repo overlap)},$model,$a->{gold},$best,$t,$calls,
            $hit,$quarter,$half,$full,@reach,@others),"\n";
    }
    die "extras $k" if keys %{$by{$k}};
    delete $by{$k};
}
die "unaccounted rows" if keys(%by) || grep({$_->{view} eq 'all'} values %$cases) ||
    grep({$_->{arm} eq 'base'} values %$receipts);
