use strict;
use warnings FATAL => 'all';
use FindBin;
use lib $FindBin::Bin;
use AtlasTables qw(index_by);
use Digest::SHA qw(sha1_hex);

my $root=shift or die "expected intake mirror directory";
my $k='TRAFODION-5';
my $pair=index_by("results/nineteenth-pairs.csv","issue")->{$k};
my @git=('git','-C',"$root/trafodion.git");
$ENV{GIT_NO_LAZY_FETCH}=$ENV{GIT_NO_REPLACE_OBJECTS}=1;
sub git {
    open my $h,'-|',@git,@_ or die $!;
    local $/;
    my $b=<$h>;
    close $h or die "git @_";
    return $b;
}
my $java='core/sql/executor/HTableClient.java';
my $cpp='core/sql/sqlshare/CatSQLShare.cpp';
my @changed=split /\0/,git('diff-tree','--no-commit-id','--no-renames','-r','--name-only','-z',@$pair{qw(parent fix)});
die "scope" unless "@changed" eq "$java $cpp";
sub file {
    my ($rev,$path,$oid)=@_;
    die "path" unless git('rev-parse',"$pair->{$rev}:$path") eq "$oid\n";
    my $data=git('cat-file','blob',$oid);
    die "bytes" unless sha1_hex("blob ".length($data)."\0".$data) eq $oid;
    return $data;
}
my $old=file('parent',$java,'deb767fd38761815a35b10a17d395e76ed35f428');
my $new=file('fix',$java,'c3c170e98a7fbb5176e7e4dc3078bf826c21c710');
die "Java change" unless ($old=~s/logger\.error\("Asynchronos Thread/logger.error("Asynchronous Thread/g)==1 && $old eq $new;
my $a=file('parent',$cpp,'8e2ad152a030d82719ef3700492ae3d9420d9129');
my $b=file('fix',$cpp,'ce91760e0fe0435139c27fdb17e6d40e7264ebb8');
for my $s ($a,$b) {
    for my $re (qr/#define MASK1? 0x1ffffffffffffLL/,qr/highOrderBits = highOrderBits << 49;/) {
        die "packing" unless (()=$s=~/$re/g)==2;
    }
}
for my $re (qr/highOrderBits = \(monNodeId << 8\);/,qr/pidBits = pidBits & 255;/,
            qr/highOrderBits = highOrderBits \+ pidBits;/) {
    die "prior" unless (()=$a=~/$re/g)==2;
}
die "replacement" unless (()=$b=~/highOrderBits = \(monNodeId & 0x3fff\) \^ \(lnxOsTid & 0x3fff\);/g)==2;
print "node,thread,prior_high,fix_high,prior_sign,fix_sign\n";
for my $node (0,1,63,64,65,127) {
    for my $thread (0,1,255,256,16383,16384) {
        my $prior=($node<<8)+($thread&255);
        my $fixed=($node&0x3fff)^($thread&0x3fff);
        my ($p,$q)=map {($_>>14)&1} ($prior,$fixed);
        die "boundary" unless $p==($node>=64) && !$q;
        print join(',',$node,$thread,$prior,$fixed,$p,$q),"\n";
    }
}
