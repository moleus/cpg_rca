use strict;
use warnings FATAL => 'all';
use Digest::SHA qw(sha256_hex);

my ($what,$reader)=@ARGV;
die 'expected pins or membership' unless defined $what;
my $pins=$what eq 'pins';
die 'adapter' unless ($pins && @ARGV==1) || ($what eq 'membership' && @ARGV==2);
my $file=$pins?'atlas/pin_trees.pl':"$reader/history_membership.pl";
open my $f,'<:raw',$file or die "$file $!";
my $s=do {local $/; <$f>};
close $f or die;
if ($pins) {
    die $file unless sha256_hex($s) eq '262f60f542f476fb5b74d7812ee4337240bce1794a6e9a40337f06c1c74cccac';
    die $file unless ($s=~s/blob:none/tree:0/g)==2;
    die $file unless ($s=~s/\^\{tree\}/^{commit}/g)==1;
} else {
    die $file unless sha256_hex($s) eq '7a66609e373faff26a7f757532dda3031bc4ae107dd96832e7f8742825f28491';
    my $next=q{    $n+=register_pairs('earlier',rows('results/twentysecond-pairs.csv'));
    die 'intake 22' unless $n==5259;};
    die $file unless ($s=~s/twentysecond/twentythird/g)==2;
    die $file unless ($s=~s/^(    die 'intake 21'.*)$/$1\n$next/mg)==1;
}
print $s;
