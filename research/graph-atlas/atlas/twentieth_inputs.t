use strict;
use warnings FATAL => 'all';
use Test::More;
use File::Temp qw(tempdir);
use FindBin;
use lib $FindBin::Bin;
use AtlasTables qw(rows index_by);
use Digest::SHA qw(sha256_hex);
chdir "$FindBin::Bin/.." or die $!;
my $temp=tempdir(CLEANUP=>1);
my $stage="$temp/reader";
is(system($^X,'atlas/stage_twentieth.pl',$stage),0,'fresh reader');
sub read_bytes {
    open my $h,'<:raw',$_[0] or die "$_[0] $!";
    local $/;
    return <$h>;
}
is(read_bytes('twentieth.json'),read_bytes('results/reserve20.json'),'pins');
my $table=index_by('results/reserve20.csv','prefix');
is(scalar keys %$table,43);
my $reader=read_bytes("$stage/check_inputs.pl");
like($reader,qr/nineteenth => 70/);
like($reader,qr/\$count\{twentieth\}=Cohort::size/);
like($reader,qr/\$FindBin::Bin\/\$path/);
for my $file (qw(project_keys.sh check_inputs.pl project_census.pl project_observations.pl link_metadata.pl linked_trees.pl renamed_projects.pl excluded_changes.pl)) {
    like(read_bytes("$stage/$file"),qr/twentieth/,$file);
}
for my $f (qw(pairs overlap)) {
    my $ref=index_by("$stage/results/nineteenth-$f.csv",'issue');
    is(scalar keys %$ref,70);
    for my $r (rows("results/nineteenth-$f.csv"),rows("results/nineteenth-legacy-$f.csv")) {
        is_deeply(delete $ref->{$r->{issue}},$r,"$f $r->{issue}");
    }
    is(scalar keys %$ref,0);
}
my %locked;
for my $line (split /\n/,read_bytes('results/twentieth-lock.sha256')) {
    my ($sum,$file)=split /  /,$line;
    die $file if $locked{$file}++;
    is(sha256_hex(read_bytes($file)),$sum,$file);
}
ok($locked{$_},$_) for qw(twentieth-inputs.md twentieth.json atlas/remote.py atlas/edit_owners.py atlas/verify_remote.py atlas/twentieth_policy.py atlas/distance_replay.py whole/Whole.java whole/transfer.py);
if (my $root=$ENV{ARCHIVE_INPUTS}) {
    my $history="$root/twentieth-history.csv";
    if (-e $history) {
        is(sha256_hex(read_bytes($history)),'971ffb97238ec3ff3bb2ca8dbb8aac8fd3e5807bdd0deaa94fc3e56b25afd654');
        my $prior=index_by($history,'issue');
        is(scalar keys %$prior,5032);
        for my $r (rows("$stage/results/nineteenth-pairs.csv")) {
            is($prior->{$r->{issue}}{fields_sha256},$r->{fields_sha256});
        }
    }
}
done_testing;
