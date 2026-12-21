use strict;
use warnings FATAL => 'all';
use Test::More;
use File::Temp qw(tempfile);
use FindBin;
use lib $FindBin::Bin;
use LegacyArchive qw(archive_index overlap assert_new historical_replay);
use AtlasTables qw(rows index_by);
use Digest::SHA;
chdir "$FindBin::Bin/.." or die $!;

my $a = archive_index(1);
is(scalar(keys %{$a->{repo}}),27,'archive repositories');
is(scalar(keys %{$a->{issue}}),1572,'archived tickets');
is_deeply([sort keys %{$a->{source}{'HIVE-24342'}}],[qw(strict supp)],'one identity in two slices');
my $k = 'CASSANDRA-124';
my ($p,$base,$fix) = split m{/},$a->{issue}{$k};
is_deeply([overlap($a,$k,$p,$base,$fix)], [1,1,1,1,1], 'full identity');
my ($x,$y) = ('a' x 40,'b' x 40);
for my $row ([$k,'fresh',$x,$y],['FRESH-1',$p,$x,$y],['FRESH-2','fresh',$fix,$y],
             ['FRESH-3','fresh',$x,$base],['FRESH-4','kafka',$x,$y]) {
    eval { assert_new($a,@$row) };
    like($@,qr/archived project/,join(' ',@$row[0,1]));
}
ok(eval { assert_new($a,'FRESH-5','fresh',$x,$y); 1 },'disjoint');
for my $w (qw(twelfth fourteenth)) {
    my $path = "results/$w-pairs.csv";
    ok(historical_replay($w,$path),"$w replay pinned");
    my ($h,$tmp) = tempfile(UNLINK=>1);
    open my $from,'<:raw',$path or die $!;
    print {$h} $_ while <$from>;
    print {$h} "\n";
    close $from or die $!;
    close $h or die $!;
    eval { historical_replay($w,$tmp) };
    like($@,qr/changed intake/,"$w changed file");
}
eval { historical_replay('sixteenth','results/fourteenth-pairs.csv') };
like($@,qr/no historical exception/,'no exception for a new wave');

sub digest {
    my ($fh) = @_;
    my $sha = Digest::SHA->new(256)->addfile($fh);
    close $fh or die "replay failed $?";
    return $sha->hexdigest;
}

for my $mode (qw(summary cases stages peer)) {
    next if $mode eq 'peer' && !$ENV{ARCHIVE_INPUTS};
    my @extra = $mode eq 'peer' ? map { "$ENV{ARCHIVE_INPUTS}/$_" } qw(peer-hard-audit.csv casebook-peer.txt) : ();
    open my $out,'-|',$^X,'atlas/archive_overlap.pl',$mode,@extra or die $!;
    my $name = $mode eq 'summary' ? 'overlap' : $mode;
    open my $ref,'<:raw',"results/archive-$name.csv" or die $!;
    is(digest($out),digest($ref),"$name replay");
}
my $w = index_by('results/archive-overlap.csv','wave');
is_deeply([sort grep { $w->{$_}{any} } keys %$w],[qw(fourteenth kafka twelfth)],'affected cohorts');
is_deeply([@{$w->{twelfth}}{qw(project exact remaining_primary remaining_hit)}],[68,11,22,7],'joint');
is_deeply([@{$w->{fourteenth}}{qw(project exact remaining_primary remaining_hit)}],[297,90,9,6],'checked');
my @n = (0) x 5;
for my $r (values %$w) {
    next if !$r->{primary} || $r->{wave} eq 'sixteenth';
    my @v = @$r{qw(remaining_primary remaining_prior remaining_recovered remaining_reachable remaining_ceiling)};
    $n[$_] += $v[$_] for 0..4;
}
is_deeply(\@n,[166,53,56,83,107],'retrospective archive exclusion, waves 9 to 15');
done_testing();
