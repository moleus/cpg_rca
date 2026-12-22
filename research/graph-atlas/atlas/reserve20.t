use strict;
use warnings FATAL => 'all';
use Test::More;
use FindBin;
use lib $FindBin::Bin;
use AtlasTables qw(rows index_by);
use ApacheFields qw(load_json);

chdir "$FindBin::Bin/.." or die $!;
my $file='results/reserve20.json';
my $future=load_json($file);
my $table=index_by('results/reserve20.csv','prefix');
is(scalar keys %$future,43,'selected pins');
is_deeply([sort keys %$table],[sort keys %$future],'complete registry');
is_deeply([sort grep {$table->{$_}{scope} ne 'separate'} keys %$table],
    [qw(AXIS CHAINSAW DIRAPI DIRSTUDIO DL IVYDE MAVIBOT NEETHI VELTOOLS VYSPER XMLSCHEMA YOKO)],'related families');
my (%used,%old);
for my $k (sort keys %$future) {
    my ($repo,$id)=@{$future->{$k}};
    die $k unless $repo eq $table->{$k}{repo} && $id=~/^[0-9a-f]{40}$/ &&
        $table->{$k}{branch}=~/^(?:dev|main|master|trunk)$/ && !$used{lc $repo}++ && !$used{$id}++;
}
for my $r (rows('results/nineteenth-keys.csv')) {
    $old{$_}=1 for split / /,$r->{keys};
}
my @legacy=rows('results/nineteenth-legacy-pairs.csv');
is(scalar @legacy,5,'additional links also screened');
for my $r (@legacy) {
    die $r->{issue} if grep {$used{$_}} @$r{qw(parent fix repo)};
}
is_deeply([grep {$old{$_}} sort keys %$future],[],'no previous project key or known alias');
if (my $w=$ENV{ARCHIVE_INPUTS}) {
    open my $h,'-|',$^X,'atlas/later_pins.pl',$file,"$w/peer-hard-audit.csv","$w/casebook-peer.txt",
        qw(eighteenth nineteenth) or die $!;
    my @pass=<$h>;
    close $h or die 'screen';
    is_deeply(\@pass,[map {"$_ @{$future->{$_}}\n"} sort keys %$future],'through intake 19');
}
done_testing;
