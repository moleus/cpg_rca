package JoinedLogs;
use strict;
use warnings FATAL => 'all';
use Exporter 'import';
our @EXPORT_OK=qw(split_entries);
my $start=qr{(?:\d{1,2}/\d\d/\d\d|\d{4}-\d\d-\d\d)[ \t]+(?:[01]\d|2[0-3]):[0-5]\d:[0-5]\d(?:[.,]\d{1,9})?[ \t]+(?:TRACE|DEBUG|INFO|WARN(?:ING)?|ERROR|FATAL)[ \t]+[\w.\$-]+(?=[: \[])};
sub split_entries {
    my ($line)=@_;
    my @pos;
    while ($line =~ /(?<!\S)$start/g) {push @pos,$-[0]}
    return [$line] if @pos<2 || substr($line,0,$pos[0])=~/\S/;
    $pos[0]=0;
    push @pos,length $line;
    return [map {substr($line,$pos[$_],$pos[$_+1]-$pos[$_])} 0..$#pos-1];
}

1;
