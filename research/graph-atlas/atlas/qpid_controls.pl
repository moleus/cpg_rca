use strict;
use warnings;
use Digest::SHA qw(sha1_hex);

my $root=shift or die "expected intake root";
my $repo="$root/eleventh/qpid-broker-j.git";
$ENV{GIT_NO_LAZY_FETCH}=1;
$ENV{GIT_NO_REPLACE_OBJECTS}=1;
my %rev;
open my $f,'<','results/eleventh-pairs.csv' or die $!;
while (<$f>) {
    my ($k,$project,$parent,$fix)=(split /,/)[0,1,6,7];
    $rev{$k}=[$parent,$fix] if $project eq 'qpid-broker-j';
}
sub git {
    open my $g,'-|','git','-C',$repo,@_ or die $!;
    local $/;
    my $b=<$g>;
    close $g or die "missing Git object for @_";
    return $b;
}
sub source {
    my ($k,$version,$path,@patterns)=@_;
    my $sha=$rev{$k}[$version];
    die unless $sha =~ /^[a-f0-9]{40}$/;
    my $hash=git('rev-parse',"$sha:$path");
    chomp $hash;
    my $blob=git('cat-file','blob',$hash);
    die $path unless sha1_hex('blob '.length($blob)."\0".$blob) eq $hash;
    for my $p (@patterns) { die "$k $version $p" unless $blob =~ $p }
}
my $common='common/src/main/java/org/apache/qpid';
my $buf="$common/bytebuffer/QpidByteBuffer.java";
my $io="$common/transport/network/io";
my $log='broker-plugins/logging-logback/src/main/java/org/apache/qpid/server/logging/logback/RolloverWatcher.java';
source('QPID-6968',0,$buf,qr/_offset = _buffer\.position\(\);/,qr/return _buffer\.position\(\)-_offset;/,
    qr/_mark = position\(\);/,qr/void reset\(\)\s*\{\s*_buffer\.position\(_mark\);/);
source('QPID-6968',1,$buf,qr/void reset\(\)\s*\{\s*position\(_mark\);/,qr/_buffer\.position\(position \+ _offset\);/);
source('QPID-6968',0,"$common/codec/AMQDecoder.java",qr/in\.mark\(8\).*?in\.reset\(\)/s,
    qr/final byte type = in\.readByte\(\);/,qr/case 1:.*?case 2:.*?case 3:.*?case 8:.*?default:.*?Unsupported frame type/s);
source('QPID-6968',0,"$common/framing/ProtocolInitiation.java",qr/'A'.*?'M'.*?'Q'.*?'P'/,qr/new byte\[8\]/);
source('QPID-8130',0,$log,qr/return \(int\) \(o2\.getLastModified\(\) - o1\.getLastModified\(\)\);/,
    qr/Collections\.sort\(results, LAST_MODIFIED_COMPARATOR\);/);
source('QPID-8130',1,$log,qr/return Long\.compare\(o2\.getLastModified\(\), o1\.getLastModified\(\)\);/);
source('QPID-3498',0,"$io/IoNetworkConnection.java",qr/_ioReceiver\.initiate\(\);\s*_ioSender\.initiate\(\);/);
source('QPID-3498',1,"$io/IoNetworkConnection.java",qr/_ioSender\.initiate\(\);\s*_ioReceiver\.initiate\(\);/);
source('QPID-3498',0,"$io/IoSender.java",qr/senderThread\.start\(\);/);
source('QPID-3498',0,"$io/IoReceiver.java",qr/receiverThread\.start\(\);/,qr/receiver\.received\(b\);/);

print "issue,control,condition,original,corrected,expected\n";
for my $offset (0,8) {
    for my $mark (0,8) {
        my $header="AMQP".pack('C4',0,0,9,1);
        my $bytes=($offset ? $header : '').pack('CnNC',1,0,0,206).pack('CnNC',8,0,0,206);
        my $start=$offset+$mark;
        my $saved=$start-$offset;
        my ($raw,$fixed)=map {ord substr($bytes,$_,1)} ($saved,$saved+$offset);
        my $expected=$mark ? 8 : 1;
        die unless $fixed==$expected && $raw==($offset ? ($mark ? 1 : 65) : $expected);
        print "QPID-6968,frame_byte,offset=$offset mark=$mark,$raw,$fixed,$expected\n";
    }
}
sub narrowed { return unpack('l>',pack('N',$_[0] & 0xffffffff)) }
for my $delta (1,2147483647,2147483648,4294967296) {
    my $a=narrowed($delta)<=>0;
    my $b=narrowed(-$delta)<=>0;
    my $ordered=($a==1 && $b==-1) ? 1 : 0;
    die unless $ordered==($delta<2147483648);
    my $corrected=($delta<=>0)==1 && (0<=>$delta)==-1 ? 1 : 0;
    print "QPID-8130,descending_date_order,delta_ms=$delta,$ordered,$corrected,1\n";
}
my @orders=qw(RSC RCS SRC SCR CRS CSR);
for my $order (@orders) {
    next if index($order,'C')<index($order,'R');
    my $before=index($order,'R')<index($order,'S') ? 1 : 0;
    my $after=1-$before;
    my $unsafe=index($order,'C')<index($order,'S');
    die if $after && $unsafe;
    my $old_risk=$unsafe && $before ? 1 : 0;
    my $new_risk=$unsafe && $after ? 1 : 0;
    print "QPID-3498,early_callback_possible,$order,$old_risk,$new_risk,0\n";
}
