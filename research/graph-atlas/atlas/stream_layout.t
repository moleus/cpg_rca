use strict;
use warnings;
use Test::More;
use FindBin;
use lib $FindBin::Bin;
use StreamLayout qw(layouts);

my $src=<<'CODE';
class Packet {
  void encode(DataOutput out) {
    if (item.ok()) { out.writeByte(TYPE_A); out.writeLong(item.id()); out.writeInt(item.x()); }
  }
  void copy(DataInput in, DataOutput out) {
    int t=in.readUnsignedByte(); out.write(t);
    if (TYPE_A == t) { out.writeInt(in.readInt()); out.writeInt(in.readInt()); }
  }
  Token decode(DataInput in) {
    byte b=in.readByte();
    if (b == TYPE_A) {return new Token(in.readLong(),in.readInt());}
    return null;
  }
}
CODE
sub detect {return [layouts(shift,[[9,13]])]}
is_deeply detect($src),[[7,'TYPE_A',3,11,'Int Int','Long Int',8,12]],'different widths for one marker';
is_deeply [layouts($src,[])],[],'no observed reader';
is_deeply [layouts($src,[[5,13]])],[],'copier visible in stack';
is_deeply detect($src=~s/writeInt\(in\.readInt/writeLong(in.readLong/r),[],'consistent copy';
is_deeply detect($src=~s/TYPE_A ==/TYPE_B ==/r),[],'different marker';
is_deeply detect($src=~s/out\.write\(t\)/out.write(OTHER)/r),[],'marker not forwarded';
is_deeply detect($src=~s/in\.readLong/in.readInt/r),[],'reader and writer disagree';
is_deeply detect($src=~s/return new/in.skipBytes(1);return new/r),[],'skip';
is_deeply detect($src=~s/return new/serializer.consume(in); return new/r),[],'delegation';
is_deeply detect($src=~s/out\.writeInt\(in\.readInt\(\)\);/while (more) {out.writeInt(in.readInt());}/r),[],'variable-length copies';
is_deeply detect($src=~s/out\.writeByte\(TYPE_A\);/out.writeByte(TYPE_A); out.writeUTF(name);/r),[],'variable-width writer';
is_deeply detect($src=~s/void copy/} class Other { void copy/r),[],'different sibling types';
is_deeply detect(($src=~s/void copy/class Other { void copy/r)."}"),[],'nested class';
is_deeply detect($src=~s/if \(TYPE_A == t\)/\/\/ if (TYPE_A == t)/r),[],'comment';
is_deeply detect($src=~s/in\.readUnsignedByte/second.readUnsignedByte/r),[],'different input';
is_deeply detect($src=~s/\n/\r\n/gr),detect($src),'CRLF';
my $pin=$ENV{ATLAS_STREAM_CACHE};
SKIP: {
    skip 'requires Flink mirror',2 unless $pin;
    for my $pair (['505dca174128ebb3bf765778ee36d58f680d6a1e',[[157,'TAG_LATENCY_MARKER',187,'215 242','Long Int Int','Long Long Long Int',16,28]]],['89609881c1fa66294713bbb307e9bdfd03e57d9c',[]]) {
        my ($id,$expected)=@$pair;
        my $file='flink-streaming-java/src/main/java/org/apache/flink/streaming/runtime/streamrecord/StreamElementSerializer.java';
        local $ENV{GIT_NO_LAZY_FETCH}=1;
        open my $h,'-|','git','-C',"$pin/flink.git",'cat-file','blob',"$id:$file" or die $!;
        local $/;
        my $blob=<$h>;
        close $h or die $id;
        is_deeply [layouts($blob,[[199,249]])],$expected,$id;
    }
}
done_testing;
