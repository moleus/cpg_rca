use strict;
use warnings FATAL => 'all';
use Test::More;
use FindBin;
use lib $FindBin::Bin;
use AtlasTables qw(rows index_by);

for my $name ('cases','groups') {
    my $file=$name eq 'cases'?'mechanisms61':'mechanisms61-groups';
    open my $h,'<',"results/$file.csv" or die $!;
    my $out=qx{$^X atlas/mechanisms61.pl $name};
    is($?,0,$name);
    is($out,do {local $/; <$h>},'full table');
}
my $r=index_by('results/mechanisms61.csv','issue');
my $groups=index_by('results/mechanisms61-groups.csv','mechanism');
my $c=index_by('whole/results/full-roots/cases.csv','issue');
is(scalar keys %$r,60);
is(scalar keys %$groups,12);
for my $k (sort keys %$r) {
    for my $p (qw(roots:root_targets ordinary24:receiver_targets ordinaryDeep:deep_receiver_targets)) {
        my ($flag,$visits)=split /:/,$p;
        is($r->{$k}{$flag},int($c->{$k}{$visits}>0),"$k $flag");
    }
}
my $all=$groups->{all};
for my $x (rows('whole/results/alternatives/original-groups.csv')) {
    next unless $x->{group} eq 'strict' && $x->{unit} eq 'reports' && !$x->{root};
    my $key=$x->{mode} eq 'values'?'values':'walk';
    next if $key eq 'values' && $x->{depth} eq '24';
    $key.='24' if $x->{depth} eq '24';
    is($x->{walk},$all->{$key},$key);
}
is_deeply([@$all{qw(gold prior rescueFirst rescue24 rescueDeep rescueAny union lost)}],
          [246,17,21,23,29,31,48,5],'oracle accounting');
is_deeply([sort grep {$r->{$_}{rejected}} keys %$r],
          [qw(FLINK-20615 FLINK-28984 FLINK-32945 FLINK-33248)],'ordinary-only missed cases');
done_testing;
