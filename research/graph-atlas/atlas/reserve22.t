use strict;
use warnings FATAL => 'all';
use Test::More;
use FindBin;
use lib $FindBin::Bin;
use AtlasTables qw(rows index_by);
use ApacheFields qw(load_json);

chdir "$FindBin::Bin/.." or die $!;
my $file='results/reserve22.json';
my $pins=load_json($file);
my $table=index_by('results/reserve22.csv','prefix');
my (%used,%old,%counts,@separate);
for my $panel (qw(nineteenth twentieth twentyfirst)) {
    for my $r (rows("results/$panel-keys.csv")) {
        $old{$_}=1 for split / /,$r->{keys};
    }
}
for my $k (sort keys %$table) {
    my $r=$table->{$k};
    my ($p,$s,$b,$sha)=@$r{qw(repo status branch revision)};
    die $k if $used{lc $p}++ || $old{$k};
    ++$counts{$s};
    if ($s ne 'pinned') {
        ok(!$b && !$sha && !exists $pins->{$k},"$k absent");
        next;
    }
    die $k if $used{$sha}++ || $sha!~/^[a-f0-9]{40}$/ || $b!~/^(?:develop|main|master|trunk)$/;
    is_deeply($pins->{$k},[$p,$sha],$k);
    push @separate,$k if $r->{scope} eq 'separate';
}
is_deeply(\%counts,{pinned=>30,unavailable=>31});
is(scalar keys %$pins,30);
is_deeply(\@separate,[qw(CLIMATE COMMONSXML CONCERTED ESME ETCH FOR GOSSIP IOTA MESOS PIRK SINGA TESTING TRAINING UNITS)]);
for my $r (rows('results/nineteenth-legacy-pairs.csv')) {
    die $r->{issue} if grep {$used{$_}} @$r{qw(parent fix repo)};
}
my $aliases=index_by('results/reserve22-keys.csv','prefix');
is_deeply([sort keys %$aliases],[sort keys %$pins]);
my %ids;
for my $k (sort keys %$aliases) {
    my $r=$aliases->{$k};
    ok($r->{id}=~/^\d+$/ && !$ids{$r->{id}}++);
    my @names=split / /,$r->{keys};
    is_deeply(\@names,$k eq 'CASSSIDECAR' ? [qw(CASSANDRASC CASSSIDECAR)] : [$k]);
    for my $p (@names) {ok(!$old{$p}++,"$p not in previous key sets")}
}
if (my $w=$ENV{ARCHIVE_INPUTS}) {
    open my $h,'-|',$^X,'atlas/later_pins.pl',$file,"$w/peer-hard-audit.csv","$w/casebook-peer.txt",
        qw(eighteenth nineteenth twentieth twentyfirst) or die $!;
    my @pass=<$h>;
    close $h or die 'screen';
    is_deeply(\@pass,[map {"$_ @{$pins->{$_}}\n"} sort keys %$pins],'through intake 21');
}
done_testing;
