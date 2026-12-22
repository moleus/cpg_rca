use strict;
use warnings FATAL => 'all';
use Test::More;
use FindBin;
use lib $FindBin::Bin;
use AtlasTables qw(index_by);
my $f='results/channel-stages.csv';
my $index=index_by($f,qw(group channel));
my @names=qw(reports seeded owners eligible_reached eligible_positive no_input no_candidate all_zero partially_zero);
for my $sample (
    ['transfer/exact'=>228,221,221,205,205,7,16,0,160],
    ['transfer/wide'=>228,222,222,208,208,6,14,0,169],
    ['transfer/call'=>228,228,228,227,227,0,1,0,38],
    ['disjoint/exact'=>157,151,151,140,140,6,11,0,100],
    ['disjoint/wide'=>157,152,152,142,142,5,10,0,107],
    ['disjoint/call'=>157,157,157,156,156,0,1,0,32]) {
    my ($key,@want)=@$sample;
    is_deeply [@{$index->{$key}}{@names}],\@want,$key;
}
my $one=index_by('whole/results/pm-transfer/channels.csv',qw(issue channel))->{'JSPWIKI-1171/exact'};
is_deeply [@$one{qw(owners nonzero eligible_reached eligible_positive)}],[1,1,0,0],"no eligible candidate";
for my $ch (qw(exact wide call)) {
    for my $field (@names,qw(total_owners total_eligible_reached total_eligible_positive)) {
        is $index->{"transfer/$ch"}{$field},
            $index->{"shared/$ch"}{$field}+$index->{"disjoint/$ch"}{$field},"$ch $field";
    }
}
done_testing;
