use strict;
use warnings FATAL => 'all';
use Test::More;
use FindBin;
use lib $FindBin::Bin;
use AtlasTables qw(rows index_by);

my $summary=index_by('results/native-audit.csv','scope');
is_deeply([@{$summary->{all}}{qw(parents nonempty native verified parsed unsupported)}],[70,42,49772,49772,47646,2126]);
is_deeply([@{$summary->{trafodion}}{qw(parents parsed)}],[11,40648]);
my @uid=rows('whole/results/native/uid.csv');
my $edits=index_by('results/nineteenth-edits.csv','issue','id');
my ($java)=grep {$_->{language} eq 'java'} @uid;
my $release=$edits->{'TRAFODION-5/36115'};
is($java->{node},"java:$release->{id}");
like($release->{method},qr/:$java->{lo}-$java->{hi} release$/);
my $paths=index_by('results/uid-paths.csv','version','function');
is(scalar keys %$paths,4);
for my $name (qw(generateUniqueValue generateUniqueValueFast)) {
    my $p=$paths->{"parent/$name"};
    isnt($p->{blob},$paths->{"fix/$name"}{blob});
    my ($line)=split / /,$p->{node_path};
    my @spans=grep {$_->{blob} eq $p->{blob} && $_->{first}<=$line && $line<$_->{first}+$_->{lines}} @uid;
    is(scalar @spans,1);
    my $s=$spans[0];
    is($s->{node},$name=~/Fast/?'6902.118':'6902.4');
    is($s->{kind},'function');
    is(scalar(split / /,$s->{writes}),3);
    ok($s->{lo}<=$p->{start} && $p->{start}<$p->{high_decl} && $p->{high_decl}<$line && $line<$p->{return} && $p->{return}<=$s->{hi});
}
my @old=rows('results/old-lines.csv');
is(scalar @old,58);
is(scalar(keys %{ {map {$_->{issue}=>1} @old} }),29);
for my $f (qw(exact_same_hunk trimmed_same_hunk exact_file trimmed_file identifier_carried log_sink)) {
    my %expect=(exact_same_hunk=>0,trimmed_same_hunk=>2,exact_file=>3,trimmed_file=>6,identifier_carried=>16,log_sink=>10);
    is(scalar(grep {$_->{$f}} @old),$expect{$f},$f);
}
is(scalar(grep {length $_->{identifier_carried}} @old),51);
my @logs=grep {$_->{log_sink} && !($_->{unbound} || $_->{control} || $_->{receiver} || $_->{unresolved})} @old;
is(scalar @logs,5);
is_deeply([sort map {$_->{issue}} grep {!$_->{trimmed_file}} @logs],[qw(FLINK-18242 ZOOKEEPER-907)]);
done_testing();
