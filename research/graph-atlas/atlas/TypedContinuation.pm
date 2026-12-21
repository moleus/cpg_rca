package TypedContinuation;
use strict;
use warnings FATAL => 'all';
use Exporter 'import';
use ReportChannels qw(observations);
our @EXPORT_OK=qw(diagnostics conversions);

sub diagnostics {
    my ($text)=@_;
    my ($logs,$headers)=observations($text);
    my %accepted=map {$_=>1} (@$logs,grep {!/^\s*Suppressed:/} @$headers);
    my @lines=split /\R/,$text;
    my @out;
    for my $i (2..$#lines) {
        next unless $accepted{$lines[$i-2]} && $lines[$i-2] =~ /\bErrors:\s*$/ && $lines[$i-1] =~ /^\s*$/;
        next unless $lines[$i] =~ /^\s*Error in expression at index -?\d+\.\s+Error: Missing function implementation: \[([^\]\r\n]{1,256})\]\./;
        my $signature=$1;
        my ($to,$from)=$signature =~ /^cast([A-Z]\w*)\(([A-Z]\w*)-\w+\)$/;
        push @out,{line=>$i+1,signature=>$signature,transfer=>defined $to ? "$from->$to" : ''};
    }
    return \@out;
}
sub conversions {
    return [map {$_->{transfer}} grep {length $_->{transfer}} @{diagnostics(@_)}];
}

1;
