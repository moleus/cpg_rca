package ExceptionHeaders;
use strict;
use warnings FATAL => 'all';
use Digest::SHA qw(sha256_hex);
use Encode qw(encode_utf8);
use Exporter 'import';
our @EXPORT_OK=qw(headers);

sub headers {
    my ($text)=@_;
    my %counts;
    for my $line (split /\R/, $text // '') {
        next unless $line =~ /^\h*(?:(Caused by:|Suppressed:|Exception in thread "[^"]+")\h+)?((?:[a-zA-Z_\$][a-zA-Z0-9_\$]*\.)+[A-Z_\$][a-zA-Z0-9_\$]*(?:Exception|Error|Throwable)|java\.lang\.(?:Exception|Error|Throwable)):\h+(.+?)\h*$/;
        my ($prefix,$type,$message)=($1 // '',$2,$3);
        next if $message =~ /^\h*$/;
        my $role=$prefix eq 'Caused by:' ? 'cause' : $prefix eq 'Suppressed:' ? 'suppressed'
            : length($prefix) ? 'thread' : 'bare';
        my $digest=sha256_hex(encode_utf8($message));
        $counts{join(',', $type, $role, $digest)}++;
    }
    return map { "$_,$counts{$_}" } sort keys %counts;
}

1;
