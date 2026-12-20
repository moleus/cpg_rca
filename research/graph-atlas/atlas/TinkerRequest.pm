package TinkerRequest;
use strict;
use warnings;
use Exporter 'import';
our @EXPORT_OK=qw(message_id incompatible);

sub message_id {
    my ($line)=@_;
    my $uuid=qr/[0-9a-f]{8}-(?:[0-9a-f]{4}-){3}[0-9a-f]{12}/;
    my ($id)=$line=~/\A\[WARN\] \? - A timeout occurred during traversal evaluation of \[RequestMessage\{, requestId=($uuid), op='bytecode', processor='traversal', args=.*\}\] - consider increasing the limit given to evaluationTimeout\s*\z/;
    return unless defined $id && $id !~ /^(?:[0-]{36}|[f-]{36})$/;
    return $id;
}

sub incompatible {
    my ($a,$b)=map { scalar message_id($_) } @_;
    return defined($a) && defined($b) && $a ne $b ? 1 : 0;
}
1;
