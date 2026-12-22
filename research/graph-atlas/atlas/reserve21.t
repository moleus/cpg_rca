use strict;
use warnings FATAL => 'all';
use Test::More;
use FindBin;
use lib $FindBin::Bin;
use AtlasTables qw(rows index_by);
use ApacheFields qw(load_json);

chdir "$FindBin::Bin/.." or die $!;
my $file='results/reserve21.json';
my $pins=load_json($file);
my $table=index_by('results/reserve21.csv','prefix');
my (%used,%old,%counts,@separate);
for my $panel (qw(nineteenth twentieth)) {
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
is_deeply(\%counts,{pinned=>60,unavailable=>14,no_heads=>1});
is(scalar keys %$pins,60);
is_deeply(\@separate,[qw(CHAIN COMMONSRDF DAEMON FUNCTOR JCI JELLY LOGGING NPANDAY NUMBERS ODFTOOLKIT ONAMI PEGASUS PIO PROVISIONR PROXY RNG SENTRY STATISTICS STRATOS TOREE WEAVER YUNIKORN ZIPKIN)]);
for my $r (rows('results/nineteenth-legacy-pairs.csv')) {
    die $r->{issue} if grep {$used{$_}} @$r{qw(parent fix repo)};
}
if (my $w=$ENV{ARCHIVE_INPUTS}) {
    open my $h,'-|',$^X,'atlas/later_pins.pl',$file,"$w/peer-hard-audit.csv","$w/casebook-peer.txt",
        qw(eighteenth nineteenth twentieth) or die $!;
    my @pass=<$h>;
    close $h or die 'screen';
    is_deeply(\@pass,[map {"$_ @{$pins->{$_}}\n"} sort keys %$pins],'through intake 20');
}
done_testing;
