use strict;
use warnings FATAL => 'all';
use FindBin;
use lib $FindBin::Bin;
use AtlasTables qw(rows index_by);
use List::Util qw(min);
my $dist=index_by("whole/results/pm-transfer/depth.csv",qw(issue id));
my $cases=index_by("results/line-ceiling-cases.csv","issue");
my $signals=index_by("results/signal-limits.csv",qw(issue model));
my $choice=index_by("results/rank-frontier.csv",qw(issue model));
my $fam=index_by("results/target-families.csv","issue");
my $con=index_by("whole/results/contrast-transfer/cases.csv",qw(issue model view));
my %by;
for my $e (rows("results/consistent-targets.csv")) {
    my $k=$e->{issue};
    my $d=delete $dist->{"$k/$e->{id}"};
    die "distance $k" unless $d && $e->{wave} eq $d->{wave} && $e->{original}==$d->{deep_receiver};
    next if $e->{overlap} eq 'development';
    die "missing $k" unless $fam->{$k};
    push @{$by{$k}},[$d->{deep_bothcall},$d->{deep_receiver},$e->{consistent}];
}
die "extra distance" if keys %$dist;
print join(',',qw(wave issue repo overlap family gold nearest group receiver consistent retrieved expr hard_hit initialized registered agreement contrast data_reached joint positive half first43 both86)),"\n";
for my $k (sort keys %$fam) {
    my $f=$fam->{$k};
    my $c=delete $cases->{$k};
    my $x=$by{$k};
    my @n;
    for my $i (0..2) {
        my @v=grep {$_>0} map {$_->[$i]} @$x;
        my $want=$i==0?$c->{deep_bothcall_targets}:$i==1?$c->{deep_receiver_targets}:$f->{consistent};
        die "path $k" unless $want==@v;
        push @n,@v ? min(@v):-1;
    }
    my $s=$signals->{"$k/registered"};
    my $p=$con->{"$k/registered/all"};
    my $r=$choice->{"$k/registered"};
    my $t=$choice->{"$k/initialized"};
    die "alignment $k" unless $f->{gold}==@$x && $f->{gold}==$r->{gold}
        && $r->{base}==$f->{registered} && $t->{base}==$c->{initialized}
        && $s->{final}==$p->{half} && $p->{base}==$r->{base} && $s->{rank}==$r->{base}
        && $f->{overlap} eq $c->{overlap} && $s->{overlap} eq $r->{overlap};
    my $g=$n[0]<0?'unreached':$n[0]>=3?'distant':'near';
    print join(',',@$f{qw(wave issue repo overlap family gold)},$n[0],$g,@n[1,2],@$f{qw(retrieved expr hard_hit)},
        $c->{initialized},$r->{base},$s->{final},$p->{contrast},@$s{qw(data joint positive half)},
        $r->{best},min($r->{best},$t->{best})),"\n";
}
die "extra cases" unless keys(%$cases)==10 && keys(%by)==keys(%$fam);
die "development" if grep {$_->{overlap} ne 'development' || $_->{wave} ne 'seventeenth'} values %$cases;
