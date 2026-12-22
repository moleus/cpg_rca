package PageContract;
use strict;
use warnings FATAL => 'all';
use Digest::SHA qw(sha1_hex sha256_hex);
use Exporter 'import';
our @EXPORT_OK=qw(contract);

my %pins=(
    hadoop=>'80ab79af064c532c891bf22909d1d95df7b7f33821730f8f3c5e7cc8df86f895',
    encoding=>'847e2a3d5bfe253d65b7eeeb2e2ac75af987950b8a727c9cb0297485c785f437',
);
my $buffer='Ljava/nio/ByteBuffer;';
my $input='Lparquet/bytes/BytesInput;';
my $view='parquet/bytes/BytesInput$ByteBufferBytesInput';
my $fs='Lorg/apache/hadoop/fs/FSDataInputStream;';
my @methods=(
    ['helper','hadoop','parquet/hadoop/util/CompatibilityUtil','getBuf',"($fs${buffer}I)$buffer"],
    ['from','encoding','parquet/bytes/BytesInput','from',"(${buffer}II)$input"],
    ['bridge','encoding',$view,'<init>',"(${buffer}IIL$view;)V"],
    ['capture','encoding',$view,'<init>',"(${buffer}II)V"],
    ['decode','hadoop','parquet/hadoop/CodecFactory$BytesDecompressor','decompress',"(${input}I)$input"],
    ['window','encoding',$view,'toByteBuffer',"()$buffer"],
);

sub bytes {
    open my $h,'<:raw',shift or die $!;
    local $/;
    return scalar <$h>;
}

sub verify {
    my $root=shift;
    my $pom=bytes("$root/java-exec.xml");
    die 'parent POM' unless sha1_hex("blob ".length($pom)."\0".$pom) eq '06f60fbe25a3bcd55fe4825717ea166c07412a7e';
    my %jars;
    for my $lib(sort keys %pins) {
        my $artifact="parquet-$lib";
        my $ver="1.5.1-drill-r4";
        die "$artifact POM" unless $pom=~m{<groupId>com\.twitter</groupId>\s*<artifactId>$artifact</artifactId>\s*<version>\Q$ver\E</version>};
        my $jar="$root/$artifact-$ver.jar";
        die "$lib digest" unless sha256_hex(bytes($jar)) eq $pins{$lib};
        $jars{$lib}=$jar;
    }
    return \%jars;
}

sub symbol {
    my ($pool,$i)=@_;
    my $v=$pool->[$i] // die "symbol $i";
    return ref($v) ? join(' ',map {symbol($pool,$_)} @$v) : $v;
}

sub method {
    my ($jar,$path,$name,$desc)=@_;
    open my $h,'-|','unzip','-p',$jar,"$path.class" or die $!;
    my $raw=do { local $/; <$h> };
    close $h or die "$path.class";
    my $offset=0;
    my $take=sub {
        my $n=shift;
        die 'truncated' if $offset+$n>length $raw;
        $offset+=$n;
        return substr($raw,$offset-$n,$n);
    };
    my $u2=sub {unpack('n',$take->(2))};
    my $u4=sub {unpack('N',$take->(4))};
    die 'class' unless $u4->()==0xcafebabe;
    $take->(4);
    my $size=$u2->();
    my @cp;
    for (my $i=1;$i<$size;$i++) {
        my $tag=ord $take->(1);
        if ($tag==1) {$cp[$i]=$take->($u2->())}
        elsif ($tag==3 || $tag==4) {$take->(4)}
        elsif ($tag==5 || $tag==6) {$take->(8);$i++}
        elsif ($tag==7 || $tag==8) {$cp[$i]=[$u2->()]}
        elsif ($tag>=9 && $tag<=12) {$cp[$i]=[$u2->(),$u2->()]}
        else {die "$path constant $tag"}
    }
    $take->(2);
    die $path unless symbol(\@cp,$u2->()) eq $path;
    $take->(2);
    $take->(2*$u2->());
    my @found;
    for my $kind(qw(field method)) {
        for(1..$u2->()) {
            $take->(2);
            my ($n,$d)=@cp[$u2->(),$u2->()];
            for(1..$u2->()) {
                my $a=$cp[$u2->()];
                my $data=$take->($u4->());
                next unless $kind eq 'method' && $n eq $name && $d eq $desc && $a eq 'Code';
                my $len=unpack('N',substr($data,4,4));
                my $code=substr($data,8,$len);
                my $count=unpack('n',substr($data,8+$len,2));
                my @catch;
                for my $i(0..$count-1) {
                    my ($lo,$hi,$to,$type)=unpack('n4',substr($data,10+$len+8*$i,8));
                    push @catch,[$lo,$hi,$to,symbol(\@cp,$type)];
                }
                push @found,{code=>$code,cp=>\@cp,catch=>\@catch};
            }
        }
    }
    die "$path $name $desc" unless @found==1;
    return $found[0];
}

sub contract {
    my $jars=verify(shift);
    my %record;
    for my $m(@methods) {
        my ($key,$lib,$path,$name,$desc)=@$m;
        my $f=method($jars->{$lib},$path,$name,$desc);
        my $code=$f->{code};
        my %at;
        my $pc=0;
        while ($pc<length $code) {
            my $op=ord substr($code,$pc,1);
            my ($width,$detail)=(1,'');
            if ($op>=0xb2 && $op<=0xb9 || $op==0xbb || $op==0xbd || $op==0x13) {
                $detail=symbol($f->{cp},unpack('n',substr($code,$pc+1,2)));
                $width=$op==0xb9 ? 5 : 3;
            } elsif ($op==0x99 || $op==0x9a || $op==0xa7 || $op==0xc6) {
                $detail=$pc+unpack('s>',substr($code,$pc+1,2));
                $width=3;
            } elsif ($op==0x12 || $op==0x15 || $op==0x19 || $op==0x36 || $op==0x3a || $op==0xbc) {
                $detail=ord substr($code,$pc+1,1);
                $width=2;
            } elsif ($op!=0x01 && $op!=0x03 && $op!=0x04 && !($op>=0x1b && $op<=0x1d)
                && !($op>=0x2a && $op<=0x2d) && !($op>=0x4c && $op<=0x4e)
                && $op!=0x53 && $op!=0x57 && $op!=0x59 && $op!=0xb0 && $op!=0xb1 && $op!=0xbf) {
                die "$key pc $pc unsupported $op";
            }
            $at{$pc}=[$op,$detail];
            $pc+=$width;
        }
        die "$key length" unless $pc==length $code;
        $record{$key}={at=>\%at,catch=>$f->{catch},method=>"$path.$name$desc",digest=>sha256_hex($code)};
    }
    return \%record;
}
1;
