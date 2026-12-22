use strict;
use warnings;
use FindBin;
use lib $FindBin::Bin;
use AtlasTables qw(rows);
use Test::More;
use List::Util qw(sum);

my $path='results/review75.csv';
open my $f,'<:raw',$path or die $!;
open my $h,'-|',$^X,'atlas/review75.pl' or die $!;
{
    local $/;
    is(scalar <$h>,scalar <$f>,'all review receipts');
}
ok(close($h),'replay status');
close $f or die;
my @r=rows($path);
my @rest=grep {$_->{issue} ne 'JUDDI-91' && $_->{issue} ne 'ODE-65'} @r;
for my $col (qw(edits retrieved expr called clean)) {
    my $total={edits=>248,retrieved=>170,expr=>247,called=>201,clean=>160}->{$col};
    my $other={edits=>87,retrieved=>46,expr=>86,called=>80,clean=>54}->{$col};
    is(sum(map {$_->{$col}} @r),$total,"all $col");
    is(sum(map {$_->{$col}} @rest),$other,"smaller changes $col");
}
is(scalar(grep {!$_->{headers} && !$_->{frames}} @r),18,'only log channel');
is(scalar(grep {$_->{clean}} @r),28,'production routes per report');
ok(!scalar(grep {$_->{best}<=10 || $_->{clean}>$_->{called} || $_->{called}>$_->{edits}} @r),'nested counts and misses');
is(scalar(grep {$_->{separate}} @r),32,'subset retained');
is(scalar(grep {$_->{mechanism} eq 'build' && $_->{issue} eq 'HAMA-950'} @r),1,'dependency retained');
done_testing();
