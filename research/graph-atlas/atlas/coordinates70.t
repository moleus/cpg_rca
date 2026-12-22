use strict;
use warnings FATAL => 'all';
use Test::More;
use FindBin;
use lib $FindBin::Bin;
use AtlasTables qw(rows index_by);
for my $s ('','-bounds') {
    my $opt=$s ? 'bounds' : '';
    my $out=qx{$^X atlas/coordinates70.pl $opt};
    is $?,0;
    open my $h,'<',"results/coordinates70$s.csv" or die $!;
    is $out,do {local $/; <$h>};
}
my $d=index_by('results/coordinates70.csv','group');
is_deeply [@{$d->{all}}{qw(reports files methods seen resolved expression complete)}],
    [1964,2326376,23625965,1182,1053,1008,50];
is_deeply [@{$d->{all}}{qw(coordinates absent ambiguous unique matched)}],[25995,18002,172,7821,6850];
is_deeply [@{$d->{ranked}}{qw(reports methods)}],[445,5550510];
is_deeply [@{$d->{hard}}{qw(reports seen resolved expression)}],[145,73,64,63];
is_deeply [@{$d->{callOnlySeparate}}{qw(reports seen resolved expression)}],[32,15,12,11];
for my $r (values %$d) {
    die $r->{group} unless $r->{seen}==$r->{resolved}+$r->{noResolution}
        && $r->{resolved}==$r->{expression}+$r->{noExpression}
        && $r->{unique}+$r->{absent}+$r->{ambiguous}==$r->{coordinates}
        && $r->{unique}>=$r->{matched} && $r->{complete}<=$r->{expression};
}
my $b=index_by('results/coordinates70-bounds.csv','group');
for my $k (sort keys %$b) {
    my $r=$b->{$k};
    is $r->{n},$d->{$k}{reports};
    is $r->{lines},$r->{base}+$r->{newLines};
    is $r->{declarations},$r->{base}+$r->{newDeclarations};
    is $r->{coordinates},$r->{base}+$r->{newCoordinates};
    ok $r->{lines}<=$r->{declarations} && $r->{declarations}<=$r->{coordinates} && $r->{coordinates}<$r->{need};
}
is_deeply [@{$b->{hard}}{qw(base coordinates declarations lines need)}],[44,103,94,93,116];
is_deeply [@{$b->{hardSeparate}}{qw(base coordinates declarations lines need)}],[32,70,63,62,81];
is_deeply [@{$b->{recentHard}}{qw(base coordinates declarations lines need)}],[3,4,4,4,7];
done_testing;
