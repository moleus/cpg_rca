use strict;
use warnings FATAL => 'all';
use FindBin;
use lib $FindBin::Bin;
use ReportChannels qw(observations);
use JSON::PP qw(encode_json decode_json);

while (my $line=<STDIN>) {
    my $value=decode_json($line);
    die "expected a description" if ref($value);
    my ($log,$headers,$frames)=observations($value);
    my @main=grep { !/^\s*Suppressed:/ } @$headers;
    print encode_json([$log,\@main,$frames]),"\n";
}
