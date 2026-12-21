use strict;
use warnings FATAL => 'all';
use Test::More;
use FindBin;
use lib $FindBin::Bin;
use AtlasTables qw(rows index_by);
use EventReuse qw(profile compare_events);
chdir "$FindBin::Bin/.." or die $!;
my $x=profile(['01:00:00 ERROR failed at 3','01:00:01 INFO ready'],[],['a.B.run(B.java:21)'],['a/B.java:2-4 run']);
my $y=profile(['03:00:00 ERROR failed at 7','03:00:01 INFO ready'],[],['a.B.run(B.java:11)'],['a/B.java:4-6 run']);
my $z=profile(['03:00:01 INFO ready','03:00:00 ERROR failed at 7'],['a.BadException'],[],['b/B.java:4-6 run']);
my @cols=qw(line shape error category header frame subset sequence combined file method);
is_deeply([@{compare_events($x,$y)}{@cols}],[1,2,1,0,0,1,1,1,1,1,1]);
is_deeply([@{compare_events($y,$z)}{@cols}],[2,2,1,0,0,0,1,0,0,0,0]);
is_deeply(compare_events($z,$x),compare_events($x,$z));
my $blank=profile([],[],[],[]);
is_deeply([@{compare_events($blank,$blank)}{@cols}],[(0)x11]);
my %skip=map {$_->{issue}=>1} grep {$_->{label} eq 'unassessed'} rows('results/failed-cases.csv');
$skip{'QPID-8477'}=1;
my (%repos,%waves,%ids,%file,%method);
for my $r (rows('results/explicit-types.csv')) {
    next if !$r->{primary} || $skip{$r->{issue}};
    push @{$repos{$r->{repo}}},$r->{issue};
    ++$waves{$r->{wave}};
    ++$ids{$r->{issue}};
}
is(scalar keys %ids,288);
is(scalar keys %repos,48);
for my $w (keys %waves) {
    for my $r (rows($w eq 'original' ? 'whole/results/full-roots/targets.csv' : "whole/results/$w/targets.tsv.gz")) {
        my $q=$r->{issue};
        next unless $ids{$q};
        my ($p,$n)=split /:\d+-\d+ /,$r->{method},2;
        $file{$q}{$p}=1;
        $method{$q}{"$p $n"}=1;
    }
}
is(scalar keys %method,288);
my $table=index_by('results/event-reuse.csv',qw(repo left right));
is(scalar keys %$table,2728);
my (%counts,%reports);
for my $repo (sort keys %repos) {
    my @qs=sort @{$repos{$repo}};
    while (@qs) {
        my $a=shift @qs;
        for my $b (@qs) {
            my $key="$repo/$a/$b";
            my $t=delete $table->{$key} or die $key;
            for my $k (qw(method file)) {
                my $bag=$k eq 'file' ? \%file : \%method;
                die $key unless $t->{$k}==grep {exists $bag->{$b}{$_}} keys %{$bag->{$a}};
            }
            die $key if ($t->{line} || $t->{error} || $t->{subset}) && !$t->{shape};
            die $key if $t->{combined}>$t->{sequence} || $t->{sequence}>$t->{subset};
            for my $s (@cols) {
                next unless $t->{$s};
                ++$counts{$s}{pairs};
                $reports{$s}{$_}=1 for ($a,$b);
                $counts{$s}{$_}+=($t->{$_}>0) for qw(file method);
            }
        }
    }
}
is(scalar keys %$table,0);
for my $c (qw(pairs file method)) {
    my $ref={
        pairs=>[40,62,12,309,15,561,9,1,0,33,11],
        file=>[1,1,0,7,1,7,0,0,0,33,11],
        method=>[0,0,0,3,1,2,0,0,0,11,11]
    };
    is_deeply([map {$counts{$_}{$c}//0} @cols],$ref->{$c},$c);
}
is_deeply([map {scalar keys %{$reports{$_}}} @cols],[49,61,20,102,14,128,14,2,0,52,21]);
done_testing;
