use strict;
use warnings FATAL => 'all';
use Test::More;
use File::Temp qw(tempdir);
use FindBin;
use lib $FindBin::Bin;
require "cloud_scratch.pl";

my $dir=tempdir(CLEANUP=>1);
my $durable="$dir/releases";
my $cache="$dir/mirrors";
mkdir $durable or die $!;
mkdir $cache or die $!;
ok(!eval {prepare($durable,$dir,$cache);1} && $@=~/durable volume/,'no fallback to durable disk');
{
    no warnings qw(redefine once);
    local *main::volume=sub { $_[0] eq $durable ? 1 : 2 };
    local %ENV=%ENV;
    @ENV{qw(GIT_CONFIG_COUNT GIT_CONFIG_KEY_0 GIT_CONFIG_VALUE_0)}=(1,'atlas.probe','stable');
    ok(!eval {prepare($durable,$dir,$durable);1} && $@=~/another volume/,'reject unexpected cache volume');
    prepare($durable,$dir,$cache);
    is($ENV{TMPDIR},abs_path($dir),'private temp path');
    for my $x (['atlas.probe','stable'],['gc.auto','0'],['maintenance.auto','false']) {
        open my $f,'-|','git','config','--get',$x->[0] or die $!;
        chomp(my $v=<$f>);
        close $f or die $!;
        is($v,$x->[1],$x->[0]);
    }
}
done_testing;
