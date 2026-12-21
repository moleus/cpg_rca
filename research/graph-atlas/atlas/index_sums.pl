use strict;
use warnings FATAL => 'all';
use Digest::SHA;
use IPC::Open2;

my $check=@ARGV && $ARGV[0] eq '--check' ? shift : '';
die "usage: perl atlas/index_sums.pl [--check]" if @ARGV || !-f 'atlas/index_sums.pl';
open my $ls,'-|','git','ls-files','--stage','-z','--','.' or die $!;
my @rows;
{
    local $/="\0";
    while (<$ls>) {
        chomp;
        next if !$check && /^100644 [0-9a-f]{40,64} [123]\tSHA256SUMS$/;
        die "unexpected index entry" unless /^100(?:644|755) ([0-9a-f]{40,64}) 0\t([^\r\n\t\\]+)$/;
        push @rows,[$1,$2] unless $2 eq 'SHA256SUMS';
    }
}
close $ls && @rows or die "missing index";
my $pid=open2(my $from,my $to,'git','cat-file','--batch');
my $expected;
if ($check) {
    open $expected,'-|','git','show',':./SHA256SUMS' or die $!;
}
my @wrong;
for my $row (@rows) {
    my ($oid,$path)=@$row;
    print $to "$oid\n" or die $path;
    my $head=<$from>;
    die $path unless defined($head) && $head =~ /^$oid blob (\d+)\n$/;
    my $left=$1;
    my $hash=Digest::SHA->new(256);
    while ($left>0) {
        my $n=read $from,my $bytes,($left>1048576 ? 1048576 : $left);
        die "incomplete $path" unless $n;
        $hash->add($bytes);
        $left-=$n;
    }
    die "separator $path" unless <$from> eq "\n";
    my $digest=$hash->hexdigest."  $path\n";
    if ($check) {
        my $line=<$expected>;
        push @wrong,$path unless defined($line) && $line eq $digest;
    } else {
        print $digest or die $!;
    }
}
close $to or die $!;
close $from or die $!;
waitpid($pid,0)==$pid && $?==0 or die "git cat-file";
if ($check) {
    die "extra entries" if defined <$expected>;
    close $expected or die $!;
    die "different entries: ".join(', ',@wrong)."\n" if @wrong;
    print scalar(@rows)," entries checked against index\n";
}
