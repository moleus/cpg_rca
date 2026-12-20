use strict;
use warnings;
use Test::More;
use File::Temp qw(tempdir);
use IO::Compress::Gzip qw(gzip);
use FindBin;
use lib $FindBin::Bin;
use ApacheFields qw(stamp log_lines production);

my $dir = tempdir(CLEANUP => 1);
my $id = 'DEMO-1';
my $out = "$dir/scores";
my $archive = "$dir/$id.all.tsv.gz";
my $prefix = "$dir/batch";
my $top = 's/Writer.java:1-4 init';
my $peer = 's/Peer.java:2-5 init';
my $unused = 's/Other.java:8-9 other';
my $prior = 's/Missing.java:7-8 old';
my $test = 'src/test/TestSetup.java:1-4 init';
my $inputs = join('',map { "$id\tall\t$_\t0.01\n" } ($top,$peer,$prior));
gzip \$inputs => "$prefix-features.tsv.gz" or die $!;
my $trace = join('',map { join("\t",'P',0,@$_)."\n" }
    [1,2,'argument','1@s/Writer.java:2/read/MAX_VALUE'],[2,3,'use','2@s/X.java:1/parameter/n'],
    [3,4,'assign','3@s/X.java:1/read/n'],[4,5,'store','4@s/X.java:1/write/x'],
    [5,6,'load','5@s/X.java:2/instance/x'],[6,0,'null','6@s/Y.java:3/read/x']);
sub record {
    my ($i,$key,$w,$role) = @_;
    return join("\t",'R',$i,$key,(0)x6,$role,$w ? (5,1) : (-1,0),((-1,0)x7))."\n";
}
my $graph = $trace.record(1,$top,1,0).record(2,$peer,1,0).record(3,$unused,0,0).
    record(4,$test,1,0).record(5,'s/Log.java:1-5 report',1,1)."S\tmethods\t5\nD\t".('a'x64)."\n";
gzip \$graph => $archive or die $!;
sub run {
    my ($key) = @_;
    my $target = "$id\t$key\n";
    gzip \$target => "$prefix-targets.tsv.gz" or die $!;
    open my $h,'-|',$^X,"$FindBin::Bin/project_rank.pl",$dir,$prefix,$id,$out or die $!;
    my $header = <$h>;
    my $result = <$h>;
    close $h or die $!;
    chomp($header,$result);
    my %r;
    @r{split /,/, $header} = split /,/, $result;
    open my $f, '<', $out or die $!;
    my @lines = <$f>;
    close $f or die $!;
    return (\%r,join('',@lines));
}
my ($report,$predictions) = run($top);
is($report->{pool},6,'union includes the unmatched prior and all declarations');
is($report->{added},3,'all unscored declarations added');
is($report->{unmatched},1,'old method without a matching declaration retained');
is($report->{combined},2,'worst position of ties');
is($report->{literal},2,'test and root retained without origin boost');
is($report->{initialized},3,'old tie reproduced');
my ($changed,$again) = run($unused);
is($changed->{combined},6,'unreachable method remains ranked');
is($again,$predictions,'replacing evaluation truth leaves predictions unchanged');
is(stamp('2025-01-03T02:03:04.500+0200'),stamp('2025-01-03T00:03:04.500+0000'),'time zone conversion');
eval { stamp('2025-01-03 02:03:04') };
ok($@,'reject missing timezone');
is(scalar log_lines("ERROR: one\nINFO - two\nnot INFO\nat c.m(X.java:1)"),2,'level gates');
ok(production('s/Foo.java') && !production('src/test/Foo.java'),'production indicator');
{
    my $it = 'mod/src/it/java/SetupIT.java:1-4 init';
    my $sample = $graph;
    $sample =~ s/\Q$test\E/$it/ or die $!;
    gzip \$sample => $archive or die $!;
    local $ENV{ATLAS_INTAKE} = 'twelfth';
    my ($original) = run($top);
    is($original->{literal},3,'archived intake retains the original test bonus');
    $ENV{ATLAS_INTAKE} = 'future';
    my ($next) = run($top);
    is($next->{literal},2,'new intake drops the integration test bonus');
    is($next->{pool},6,'test declarations still present');
    ok(production('src/main/java/it/X.java','future'),'package named it is production');
    gzip \$graph => $archive or die $!;
}
my $empty = "issue\tmethod\n";
gzip \$empty => "$prefix-targets.tsv.gz" or die $!;
my $zero = "issue\tscope\tmethod\tinitialized\n";
gzip \$zero => "$prefix-features.tsv.gz" or die $!;
open my $pipe,'-|',$^X,"$FindBin::Bin/project_rank.pl",$dir,$prefix,$id,'-','--intake' or die $!;
my $head = <$pipe>;
my $line = <$pipe>;
close $pipe or die $!;
chomp($head,$line);
my %stats;
@stats{split /,/, $head} = split /,/, $line;
is_deeply([@stats{qw(pool prior gold mapped initialized combined)}],[5,0,0,0,0,0],'unmapped intake kept without a hit');
done_testing;
