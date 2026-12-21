use strict;
use warnings FATAL => 'all';
use FindBin;
use lib $FindBin::Bin;
use AtlasTables qw(index_by);

my $path='whole/results';
my @columns=qw(reports sites unique ambiguous absent with_site with_unique with_edit prior promoted gain loss);
my %counts;
sub hit {return 0+($_[0]>=1 && $_[0]<=10)}
for my $wave (qw(ninth tenth eleventh twelfth thirteenth fourteenth fifteenth)) {
    my $all=index_by("$path/$wave/all-audit.csv",'issue');
    my $loc=index_by("$path/direct-location/$wave.csv",'issue');
    for my $k (keys %$all) {
        my $a=$all->{$k};
        my $d=delete $loc->{$k} or die "$wave $k absent";
        die "$k inputs" if $wave ne $d->{wave} || grep {$d->{$_} ne $a->{$_}} qw(repo pool primary initialized);
        my ($n,$u,$b,$z,$m,$e,$i,$j)=@$d{qw(sites unambiguous ambiguous absent methods edited initialized rank)};
        die "$k values" if grep {!/^\d+$/} ($n,$u,$b,$z,$m,$e,$i,$j);
        die "$k partition" if $n!=$u+$b+$z || $e>$m || $m>$u || $e>$a->{mapped} || ($u && !$m);
        die "$k ranking" if $j>$d->{pool} || !!$j!=!!$i || (!$m && $i!=$j) ||
            ($e && $j>$m) || (!$e && ($j<$i || $j>$i+$m || ($j && $j<=$m)));
        die "compiler control" if $k eq 'DRILL-7153' && !($e==1 && $m==1 && $i==2 && $j==1);
        my @groups=('intake');
        if ($a->{primary}) {
            push @groups,'primary';
            push @groups,'without_site' unless $n;
            push @groups,'without_direct_edit' unless $e;
        }
        for my $scope ($wave,'all') {
            for my $g (@groups) {
                my $o=$counts{"$scope,$g"}//=[(0)x@columns];
                my @v=(1,$n,$u,$b,$z,$n>0,$u>0,$e>0,hit($i),hit($j),hit($j)&&!hit($i),hit($i)&&!hit($j));
                $o->[$_]+=$v[$_] for 0..$#columns;
            }
        }
    }
    die "$wave extras" if keys %$loc;
}
die "size" unless $counts{'all,intake'}[0]==1534 && $counts{'all,primary'}[0]==240;
print join(',',qw(wave group),@columns),"\n";
print join(',',$_,@{$counts{$_}}),"\n" for sort keys %counts;
