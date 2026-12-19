use strict;
use warnings;
use Test::More;
use FindBin;
use lib $FindBin::Bin;
use MapLifecycle qw(wrappers);
use Digest::SHA qw(sha1_hex);

my $cache=$ENV{ATLAS_MAP_CACHE} or plan skip_all=>'requires pinned Zeppelin Git cache';
$ENV{GIT_NO_LAZY_FETCH}=1;
my $file='zeppelin-interpreter/src/main/java/org/apache/zeppelin/interpreter/remote/ClientFactory.java';
my $shared='c980c4764d1457a16c2e33b17e50d52e92ef30c9';
my $fixed='b2cb78f810ea7d1c346a88d6b0eb4e7c52e157fe';
open my $in,'<','results/ninth-pairs.csv' or die $!;
while (<$in>) {
    my ($issue,$parent,$fix)=(split /,/)[0,6,7];
    next unless $issue eq 'ZEPPELIN-449' || $issue eq 'ZEPPELIN-1833';
    for my $rev ($parent,$fix) {
        open my $git,'-|','git','-C',"$cache/ninth/zeppelin.git",'cat-file','blob',"$rev:$file" or die $!;
        local $/;
        my $body=<$git>;
        close $git or die $rev;
        my $changed=$issue eq 'ZEPPELIN-1833' && $rev eq $fix;
        is(sha1_hex("blob ".length($body)."\0".$body),$changed?$fixed:$shared,"$issue $rev blob");
        my @hits=wrappers($body,[[47,63]]);
        is_deeply(\@hits,$changed?[]:[['destroyObject',71,'clientSocketMap','Client','PooledObject','60',
            'containsKey@73 get@74 remove@75']],"$issue $rev cleanup");
    }
}
done_testing(8);
