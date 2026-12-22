use strict;
use warnings FATAL => 'all';
use Test::More;
use Digest::SHA;
use File::Temp qw(tempdir);
use FindBin;
use lib $FindBin::Bin;
chdir "$FindBin::Bin/.." or die $!;
sub digest {
    open my $h,'<:raw',$_[0] or die "$_[0] $!";
    return Digest::SHA->new(256)->addfile($h)->hexdigest;
}
my $lock='results/nineteenth-lock.sha256';
is(digest($lock),'a828ab545b96b3d40e78ca1d19d28f7b0d070c48dcaa6604d25b65701ebd93da','input and policy lock');
open my $f,'<',$lock or die $!;
my %files;
while (<$f>) {
    my ($sha,$name)=/^([0-9a-f]{64})  (\S+)$/ or die $_;
    die $name if $files{$name}++;
    is(digest($name),$sha,$name);
}
is(scalar keys %files,66,'files');
is(digest('nineteenth.json'),digest('results/next-projects.json'),'same pins');
my $d=tempdir(CLEANUP=>1);
is(system($^X,'atlas/stage_nineteenth.pl',"$d/reader"),0,'stage');
my %staged=(
    check_inputs=>'f4f4183c25c6caa2610b7d460923ab7f0115aa22944284dceb83512ea11d37a9',
    project_census=>'9fe1e0cc904fbee792e9ddce67dc5de3a9b85481a341390f3340f364da0f157e',
    project_observations=>'d3de1a9b014d26c85fa87e880948d339a3d123a22ad7d5d1ec02a1eb7d5cc047',
);
for my $file (sort keys %staged) {
    is(digest("$d/reader/$file.pl"),$staged{$file},$file);
}
is(system($^X,'atlas/stage_mass.pl',$d),0,'hook');
open my $h,'<:raw',"$d/Whole.java" or die $!;
my $code=do { local $/; <$h> };
is(($code=~s/^            PathMass\.run\(g\);\n//mg),1,'one additional pass');
is(Digest::SHA::sha256_hex($code),digest('whole/Whole.java'),'worker otherwise unchanged');
if (my $w=$ENV{ARCHIVE_INPUTS}) {
    is(digest("$w/nineteenth-history.csv"),'8f9c23917e22e7a06765e9dbfea7642d4ce68cca0830b7a65613f18a730b162a','earlier ledger') if -f "$w/nineteenth-history.csv";
}
done_testing;
