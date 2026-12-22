use strict;
use warnings FATAL => 'all';
use Test::More;
use FindBin;
use lib $FindBin::Bin;
use AtlasTables qw(rows index_by);

for my $mode (qw(scores channels)) {
    open my $reader,'-|',$^X,'atlas/depth43.pl',$mode or die $!;
    open my $existing,'<',"results/depth43-$mode.csv" or die $!;
    local $/;
    is(<$reader>,scalar <$existing>,"$mode reproduced");
    close $reader or die $!;
    close $existing or die $!;
}
my $d=index_by('results/depth43-scores.csv',qw(cohort group));
my $original=index_by('results/writer-limits.csv',qw(cohort group));
for my $group (keys %$d) {
    my $r=$d->{$group};
    my $old=$original->{$group};
    is_deeply([@$r{qw(reports need labels base list listWriterDeep)}],
              [@$old{qw(n need labels registered best_seven list_path_bound)}],"$group unrestricted");
    is($r->{anyShort}+$r->{onlyLong}+$r->{noPath},$r->{reports},'one category per report');
    is($r->{within}+$r->{beyond}+$r->{absent},$r->{labels},'one category per target');
    is($r->{within}+$r->{beyond},$old->{touched},'both depth bands');
    cmp_ok($r->{listWriter},'<=',$r->{listWriterShort},'include short paths');
    cmp_ok($r->{listWriterShort},'<=',$r->{listWriterDeep},'include all paths');
    cmp_ok($r->{baseDeep},'<=',$r->{listWriterDeep},'include lists');
}
is_deeply([@{$d->{'history/hard'}}{qw(within beyond absent listWriterShort listWriterDeep)}],[57,114,479,98,107]);
is_deeply([@{$d->{'history/separate_hard'}}{qw(baseShort baseDeep listWriterShort listWriterDeep)}],[41,53,65,71]);
my $f=index_by('results/depth43-channels.csv',qw(cohort unit));
is_deeply([@{$f->{'intake/targets'}}{qw(n mapped reached field localOrParamOnly)}],[3068,3067,1158,356,280]);
is_deeply([@{$f->{'17-20/reports'}}{qw(n reached field base fieldRescue anyRescue)}],[13,5,4,4,2,3]);
is_deeply([@{$f->{'13-16/reports'}}{qw(n reached field base fieldRescue anyRescue)}],[59,18,16,17,12,14]);
done_testing;
