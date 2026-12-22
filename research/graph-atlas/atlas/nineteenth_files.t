use strict;
use warnings FATAL => 'all';
use Test::More;
use FindBin;
use lib $FindBin::Bin;
use AtlasTables qw(rows index_by);
use List::Util qw(sum);
use Digest::SHA;
my $files=index_by("results/nineteenth-files.csv","issue");
my $graphs=index_by("whole/results/nineteenth/graphs.csv",qw(issue view));
my $patch=index_by("results/patch-scope.csv","issue");
my (%fix,%pairs);
for my $w (qw(ninth tenth eleventh twelfth thirteenth fourteenth fifteenth sixteenth nineteenth nineteenth-legacy)) {
    for my $p (rows("results/$w-pairs.csv")) {
        my $k=$p->{issue};
        next unless $patch->{$k};
        die "paired" if $fix{$p->{fix}} || $pairs{$k};
        $fix{$p->{fix}}=$k;
        $pairs{$k}=$p;
    }
}
my @chains;
for my $k (sort keys %pairs) {
    my $from=$fix{$pairs{$k}{parent}};
    push @chains,"$from $k" if $from;
}
is_deeply(\@chains,["CONTINUUM-1217 CONTINUUM-1219","WAVE-332 WAVE-333"]);
is(scalar keys %pairs,298);
is(scalar keys %$patch,298);
is(scalar keys %$files,70);
my @mixed;
for my $k (sort keys %$patch) {
    my $r=$patch->{$k};
    is(sum(@$r{qw(modified added deleted type_change excluded_java native jvm scripts other)}),$r->{paths},$k);
    is($r->{modified},$pairs{$k}{files},"$k modified");
    like($r->{tree_delta},qr/^[a-f0-9]{64}$/);
    push @mixed,$k if sum(@$r{qw(native jvm scripts)});
}
is_deeply(\@mixed,[qw(CELEBORN-1424 MRELEASE-618 TRAFODION-1966 TRAFODION-2455 TRAFODION-2617 TRAFODION-2801 TRAFODION-5)]);
for my $k (sort keys %$files) {
    my $r=$files->{$k};
    my $g=$graphs->{"$k/all"};
    is_deeply([@$r{qw(parent java cpg methods)}],[@$g{qw(parent parsed digest methods)}],"$k compiler");
    is(sum(@$r{qw(java native jvm scripts other links submodules)}),$r->{entries}+$r->{nested},"$k files");
    is(sum(@$r{qw(entries nested directories)})+2,$r->{nodes},"$k nodes");
    is($r->{nodes}-2+$r->{java}+$r->{links}-$r->{unresolved},$r->{edges},"$k edges");
    like($r->{file_graph},qr/^[a-f0-9]{64}$/);
}
my @columns=qw(entries java native jvm scripts other links unresolved submodules nested directories nodes edges methods);
is_deeply([map {my $f=$_; sum map {$_->{$f}} values %$files} @columns],
    [308563,140369,49772,122,10740,108309,46,4,8,803,68981,378487,518758,1592790]);
my $uid=index_by("results/uid-layout.csv",qw(node thread));
is(scalar keys %$uid,36);
for my $r (values %$uid) {
    is($r->{prior_high},$r->{node}*256+$r->{thread}%256);
    is($r->{prior_sign},0+($r->{node}>=64));
    ok($r->{fix_high}<16384 && $r->{fix_sign}==0);
}
SKIP: {
    my $root=$ENV{NINETEENTH_INPUTS};
    skip "needs mirrors",3 unless $root;
    for my $k (qw(ARROW-17785 TRAFODION-5 WAVE-333)) {
        open my $h,'-|',$^X,'atlas/file_graph.pl',$root,$k or die $!;
        my $s=Digest::SHA->new(256);
        $s->addfile($h);
        close $h or die "$k failed";
        is($s->hexdigest,$files->{$k}{file_graph},"$k stream");
    }
}
done_testing();
