use strict;
use warnings FATAL => 'all';
use Test::More;
use FindBin;
use lib $FindBin::Bin;
use AtlasTables qw(index_by);

my $path='results/starts73.csv';
my $z=index_by($path,'group');
open my $pipe,'-|',$^X,'atlas/starts73.pl' or die $!;
my $fresh=do { local $/; <$pipe> };
ok(close($pipe),'input inventory');
open my $f,'<:raw',$path or die $!;
is($fresh,do {local $/; <$f>},'repeat');
close $f or die $!;
is_deeply([@{$z->{all}}{qw(projects n lines distinct noMethod noData matchedWithoutData stillBlank)}],
          [169,1964,16851,13534,562,570,8,546],'complete graph input');
is_deeply([@{$z->{earlierHardSeparate}}{qw(n hits noDataHits noDataMiss restoredMiss)}],
          [101,32,1,1,0],'historical hard');
is_deeply([@{$z->{laterPanel}}{qw(n hits noData)}],[8,3,0],'recent hard');
is_deeply([@{$z->{laterWider}}{qw(n projects hits noDataHits noDataMiss restoredMiss)}],
          [35,13,13,10,15,2],'extended population');
for my $col (sort keys %{$z->{laterWider}}) {
    next if $col eq 'projects' || $col eq 'group';
    is($z->{laterWider}{$col},$z->{laterPanel}{$col}+$z->{laterUnanchored}{$col}+$z->{laterOtherStart}{$col},$col);
}
for my $g (sort keys %$z) {
    my $r=$z->{$g};
    is($r->{partialLog}+$r->{partialFrame},0,"mapped method keys $g");
    is($r->{noMethod},$r->{neither},"no keys $g");
    next if $r->{hits} eq '';
    is($r->{noDataHits}+$r->{noDataMiss},$r->{noData},"no data partition $g");
    ok($r->{restoredMiss}<=$r->{noDataMiss},"restorable $g");
}
done_testing();
