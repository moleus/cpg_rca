use strict;
use warnings FATAL => 'all';
use Digest::SHA qw(sha256_hex);

open my $in, '<:raw', 'atlas/intake_pages.pl' or die $!;
local $/;
my $reader=<$in>;
close $in or die $!;
die "page reader changed" unless sha256_hex($reader) eq 'dfded005faaa22696881caae39c359f67c6d2ab1e8a7e6879a16fa4435b37f3c';
my $before='project = $p AND';
my $after='project = \"$p\" AND';
die "query" unless ($reader=~s/\Q$before\E/$after/g)==1;
print $reader;
