use strict;
use warnings FATAL => 'all';
use FindBin;
use lib $FindBin::Bin;
use AtlasTables qw(index_by);

my $root='whole/results';
my $cases=index_by("$root/alternatives/cases.csv",qw(wave issue));
my $runs=index_by("$root/diversity.csv",qw(wave issue model unit keep));
my $bounds=index_by('results/leader-bounds.csv',qw(group model));
die 'cohort' unless keys(%$cases)==232 && keys(%$runs)==3712;
my @output=qw(reports pool hits new_hits gained lost up down distinct touched retained);
my @units=qw(file pair name directory);
my %out;
for my $id (sort keys %$cases) {
    my $c=$cases->{$id};
    my $wave=$c->{wave};
    for my $model (qw(initialized supplied)) {
        for my $unit (@units) {
            for my $keep (0,5) {
                my $arm="$model/$unit/$keep";
                my $key="$id/$arm";
                my $r=$runs->{$key} or die "missing $key";
                my ($b,$a,$n,$x,$y,$d,$h,$t,$z,$g,$l)=@$r{qw(base rank pool before after distinct largest touched retained rescued displaced)};
                die "source $key" unless $c->{repo} eq $r->{repo} && $n==$c->{pool}
                    && $c->{mapped}==$c->{gold} && $b==$c->{$model};
                die "rank $key" unless 1<=$b && $b<=$n && 1<=$a && $a<=$n
                    && ($b>$keep || $a==$b) && ($b>10 || $b<=$x) && ($a>10 || $a<=$y);
                die "group $key" unless 0<=$d && $d<=$x && $x<=10 && $y<=10
                    && $h*$d>=$x && $h+$d<=$x+1 && $z>=0 && $z+$g<=$y && $z+$l<=$x
                    && ($d<10 || $z==10);
                my ($win,$loss)=(0+($b>10 && $a<=10),0+($b<=10 && $a>10));
                die "turnover $key" unless ($b>10 || $t) && $g>=$win && $l>=$loss
                    && (!$g || $a<=10) && (!$l || $b<=10) && $g+$l<=$c->{gold};
                for my $set ($wave, 'all', $wave eq 'fourteenth' ? () : 'early',
                             $wave=~/^(twelfth|thirteenth|fourteenth)$/ ? 'pooled' : ()) {
                    my $o=$out{"$set/$arm"}//={};
                    my @v=(1,$n,0+($b<=10),0+($a<=10),$win,$loss,0+($a<$b),0+($a>$b),$d,$t,$z);
                    $o->{$output[$_]}+=$v[$_] for 0..$#v;
                }
            }
        }
    }
}
print join(',',qw(group model unit keep),@output),"\n";
for my $key (sort keys %out) {
    my $o=$out{$key};
    my ($set,$model,$u,$keep)=split m{/},$key;
    die "total $key" unless $o->{hits}+$o->{gained}==$o->{new_hits}+$o->{lost};
    if ($set eq 'all') {
        die 'pool' unless $o->{reports}==232 && $o->{pool}==3112923;
    }
    if ($model eq 'initialized' && $set=~/^(twelfth|thirteenth|fourteenth|pooled)$/) {
        my $b=$bounds->{"$set/$model"} or die $key;
        die "leader comparison $key" unless $o->{reports}==$b->{reports} && $o->{hits}==$b->{hits}
            && $o->{distinct}==$b->{$u.'_distinct'} && $o->{touched}==$b->{$u.'_touch'};
    }
    print join(',', $set,$model,$u,$keep,@$o{@output}),"\n";
}
