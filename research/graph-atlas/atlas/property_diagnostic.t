use strict;
use warnings FATAL => 'all';
use Test::More;
use FindBin;
use lib $FindBin::Bin;
use PropertyDiagnostic qw(properties tier);
use AtlasTables qw(rows index_by);
use ReportChannels qw(observations);

my $h='org.example.UnrecognizedPropertyException: Unrecognized field "available" (class org.example.Entry), extra';
my $e=properties([],["Caused by: $h"]);
is_deeply($e,[['org/example','Entry','Available']],'parse receiver and property');
is_deeply(properties([$h],[$h]),$e,'deduplicate');
is_deeply(properties([],["Suppressed: $h"]),[],'suppressed');
my ($l,$x)=observations("In one run the error was $h");
is_deeply(properties($l,$x),[],'narrative');
for my $bad ('bad.name','bad name','../bad','') {
    (my $line=$h)=~s/available/$bad/;
    is_deeply(properties([],[$line]),[],'reject nonidentifier');
}
is(tier('a/org/example/Child.java:2-7 isAvailable',$e),2,'same package');
is(tier('org/example/Child.java:2-7 getAvailable',$e),2,'prefix at root');
is(tier('a/org/example/Entry.java:2-7 isAvailable',$e),0,'read type');
is(tier('abcorg/example/Child.java:2-7 isAvailable',$e),1,'wrong prefix');
is(tier('org/example/child/Child.java:2-7 isAvailable',$e),1,'subpackage');
is(tier('org/example/Child.java:2-7 setAvailable',$e),0,'setter');
is(tier('org/example/Child.java:2-7 isAvailableNow',$e),0,'not a prefix');
is(tier('org/example/Child.java:2-7 isAvailable',[]),0,'no channel');
my $all=index_by('results/property-observations.csv',qw(wave issue));
for my $r (rows('results/joined-entries.csv')) {
    my $k=$r->{wave}.'/'.$r->{issue};
    my $p=delete $all->{$k};
    is($p->{logs},$r->{lines},"$k accepted logs");
    die "$k detections" unless !$p->{logs_only} && $p->{headers_only}==$p->{properties}
        && $p->{properties}==($r->{issue} eq 'USERGRID-644');
}
is(scalar keys %$all,0,'no extras');
done_testing;
