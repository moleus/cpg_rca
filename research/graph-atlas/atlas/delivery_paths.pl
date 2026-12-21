use strict;
use warnings FATAL => 'all';
use FindBin;
use lib $FindBin::Bin;
use DecisionSource qw(decisions deliveries);
die "read one Whole stream on stdin" if @ARGV;
my ($stats,@links)=decisions(\*STDIN,undef,undef,\&deliveries);
print join("\t",'S',@$stats),"\n";
print join("\t",'W',@$_),"\n" for @links;
