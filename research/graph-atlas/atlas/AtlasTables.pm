package AtlasTables;
use strict;
use warnings FATAL => 'all';
use Exporter 'import';
use IO::Uncompress::Gunzip qw(gunzip $GunzipError);
our @EXPORT_OK = qw(rows index_by);

sub rows {
    my ($path) = @_;
    local $_;
    my ($fh, $raw);
    if ($path =~ /\.gz$/) {
        gunzip $path => \$raw or die "$path $GunzipError";
        open $fh, '<', \$raw or die $!;
    } else {
        open $fh, '<:raw', $path or die "$path $!";
    }
    my $sep = $path =~ /\.tsv/ ? qr/\t/ : qr/,/;
    chomp(my $header = <$fh>);
    my @names = split $sep, $header, -1;
    my %cols = map { $_ => 1 } @names;
    die "$path header" unless @names == keys %cols;
    my @all;
    while (<$fh>) {
        chomp;
        my @v = split $sep, $_, -1;
        die "$path row $." unless @names == @v;
        my %r;
        @r{@names} = @v;
        push @all, \%r;
    }
    close $fh or die $!;
    return @all;
}

sub index_by {
    my ($file, @fields) = @_;
    my %index;
    for my $r (rows($file)) {
        my $key = join '/', @$r{@fields};
        die "duplicate $file $key" if $index{$key};
        $index{$key} = $r;
    }
    return \%index;
}

1;
