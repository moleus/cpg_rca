package LegacyArchive;
use strict;
use warnings FATAL => 'all';
use Exporter 'import';
use Digest::SHA qw(sha256_hex);
use JSON::PP qw(decode_json);
our @EXPORT_OK = qw(archive_index overlap historical_replay assert_new);

sub member {
    my ($zip,$name,$digest) = @_;
    open my $h, '-|', 'unzip','-p',"$zip.zip",$name or die $!;
    local $/;
    my $raw = <$h>;
    close $h or die "$zip $name";
    die "$zip $name checksum" unless sha256_hex($raw) eq $digest;
    return $raw;
}

sub fields {
    my ($raw,$size) = @_;
    my ($header,@rows) = split /\r?\n/,$raw;
    die "archive count" unless @rows == $size;
    my @names = split /,/,$header,-1;
    return map {
        my @row = split /,/,$_,-1;
        die "archive columns" unless @row == @names;
        \@row
    } @rows;
}

sub record {
    my ($idx,$k,$p,$a,$b,$source) = @_;
    die "invalid archive key" unless $k =~ /^[\w]+-\d+$/ && $p =~ /^[\w.-]+$/;
    die $k unless $a =~ /^[a-f0-9]{40}$/ && $b =~ /^[a-f0-9]{40}$/ && $a ne $b;
    my $pair = join '/',$p,$a,$b;
    die "ambiguous $k" if exists $idx->{issue}{$k} && $idx->{issue}{$k} ne $pair;
    $idx->{issue}{$k} = $pair;
    $idx->{repo}{$p} = $idx->{rev}{$a} = $idx->{rev}{$b} = 1;
    $idx->{source}{$k}{$source} = 1;
}

sub archive_index {
    my ($audit) = @_;
    my $idx = {};
    my $sha = '1cf714eca2977baa7d3f71e018c4510d5e1a9609db494ed270ba8b9aa631b657';
    my $raw = member('rca-1482-lab','cases.csv',$sha);
    member('rca-graph-atlas-lab','cases.csv',$sha);
    for my $r (fields($raw,1482)) {
        record($idx,@$r[0,1,18,17],'atlas');
    }
    die "repeated archive keys" unless keys %{$idx->{issue}} == 1482;
    my $order = 'rca-log-order-lab';
    my %screen;
    for my $r (fields(member($order,'screen.csv','db9ce9b93274d5046c45f916491764ea5f8cfc6f0c7f65bc57a32dfb40ecfd38'),1482)) {
        my ($k,$p) = @$r[1,2];
        die $k unless !$screen{$k}++ && ($idx->{issue}{$k}//'') =~ m{^\Q$p\E/};
    }
    if ($audit) {
        my $digest = '9e750f4a5c07e8234ed77de6c17f119bc2116bb36685860091cbc702516c90d0';
        my $catalog = decode_json(member('rca-1482-lab','catalog.json',$digest));
        member('rca-graph-atlas-lab','catalog.json',$digest);
        die "catalog count" unless keys %$catalog == 1482;
        for my $k (keys %$catalog) {
            my $r = $catalog->{$k};
            die $k unless $r->{u} eq $k && $idx->{issue}{$k} =~ m{^\Q$r->{p}/$r->{base}\E/};
        }
    }
    for my $input (
        ['strict',13,'a72cc974e6648b6414084e484e04f70c902fe87ec5119b4b2688d4b6483a630f'],
        ['supp',81,'4e7298b6cd22d1160abc3b5e649a5dfcf879fd174f0767edf9ee9251ca3cb617']
    ) {
        my ($src,$n,$hash) = @$input;
        for my $r (fields(member($order,"$src.csv",$hash),$n)) {
            my $repo = $r->[3];
            $repo =~ s{^[^/]+/}{};
            record($idx,$r->[0],$repo,@$r[4,5],$src);
        }
    }
    die "archive count" unless keys %{$idx->{issue}} == 1572;
    return $idx;
}

sub overlap {
    my ($idx,$k,$p,$a,$b) = @_;
    my $pair = $idx->{issue}{$k};
    return (
        0 + exists($idx->{repo}{$p}), 0 + defined($pair),
        0 + exists($idx->{rev}{$a}), 0 + exists($idx->{rev}{$b}),
        ($pair//'') eq join('/',$p,$a,$b) ? 1 : 0
    );
}

sub assert_new {
    my ($idx,$k,$p,$a,$b) = @_;
    die "archived project, issue or revision $k $p\n" if grep { $_ } overlap($idx,$k,$p,$a,$b);
}

sub historical_replay {
    my ($wave,$path) = @_;
    my %frozen = (
        twelfth => '49fde2bf0279be096f2d57a2086ba5d2a59ed5b5308165bd0e9822ecaf6559c5',
        fourteenth => '4c7b803b439fe50be262f6adce6a6efdfc66ba100bfb2d29df66c2078e861336'
    );
    die "no historical exception for $wave\n" unless exists $frozen{$wave};
    open my $in,'<:raw',$path or die $!;
    my $sum = Digest::SHA->new(256)->addfile($in)->hexdigest;
    close $in or die $!;
    die "changed intake $wave\n" unless $sum eq $frozen{$wave};
    return 1;
}

1;
