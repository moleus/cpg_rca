use strict;
use warnings FATAL => 'all';
use FindBin;
use lib $FindBin::Bin;
use AtlasTables qw(rows index_by);
use ApacheFields qw(digest);
use WrappedFrames qw(body framed repaired);
use JSON::PP;
use Digest::SHA qw(sha256_hex);
use Encode qw(encode_utf8);
use Time::HiRes qw(usleep);

sub adjacent {
    my ($raw)=@_;
    my ($text,$steps)=repaired(body($raw));
    my %joined;
    for my $s (@$steps) { $joined{$_}=1 for ($s->[0]+1)..$s->[1] }
    my ($prev,@entries);
    my @lines=split /\n/,$text;
    for my $i (0..$#lines) {
        next if $joined{$i};
        my @points=$lines[$i]=~/^\s*at\s+/ ? framed($lines[$i]) : ();
        if (@points!=1) { undef $prev; next }
        my ($stem,$name,$line)=@{$points[0]};
        if (defined $prev && length($prev) && length($name) && length($stem) && $line>0 && $line<2**31) {
            push @entries,[$stem,$name,int($line),$prev];
        }
        $prev=$lines[$i]=~/\.<init>\s*\(/ ? '<init>' : $name;
    }
    return @entries;
}
sub write_lines {
    my ($out)=@_;
    print "issue\tstem\tmethod\tline\tcallee\tcount\n";
    for my $key (sort keys %$out) { print "$key\t$out->{$key}\n" }
}
sub projects {
    my ($root,@waves)=@_;
    my (%seen,%out);
    my %counts=(ninth=>215,tenth=>180,eleventh=>313,twelfth=>178,thirteenth=>91,fourteenth=>466);
    for my $wave (@waves) {
        die $wave unless $counts{$wave};
        my $pairs=index_by("results/$wave-pairs.csv",'issue');
        die "$wave intake" unless keys(%$pairs)==$counts{$wave};
        my %wanted;
        for my $q (keys %$pairs) {
            my ($prefix)=split /-/,$q;
            $wanted{$prefix}{$q}=1;
        }
        for my $prefix (sort keys %wanted) {
            for my $page (sort glob("$root/$wave/jira/$prefix/*.json")) {
                open my $h,'-|','jq','-c','--argjson','ids',encode_json($wanted{$prefix}),
                    '.issues[]|select($ids[.key])|[.key,.fields]',$page or die $!;
                while (<$h>) {
                    my ($q,$fields)=@{decode_json($_)};
                    die "$wave $q" if $seen{$q}++ || digest($fields) ne $pairs->{$q}{fields_sha256};
                    for my $v (adjacent($fields->{description}//'')) {
                        $out{encode_utf8(join("\t",$q,@$v))}++;
                    }
                }
                close $h or die $!;
                usleep 80000;
            }
        }
        die "$wave incomplete" if grep {!$seen{$_}} keys %$pairs;
    }
    write_lines(\%out);
}
sub run {
    my ($root,@waves)=@_;
    die 'expected cache' unless $root;
    return projects($root,@waves) if @waves;
    my %want=map {$_->{issue}=>$_->{desc_sha256}} grep {$_->{wave} eq 'original'} rows('results/wrapped.csv');
    my %allowed=map {join("\t",@{$_}{qw(issue stem method line)})=>1} rows('results/stack-original.tsv');
    die 'intake' unless keys(%want)==271;
    my (%seen,%out);
    for my $file (sort glob("$root/jira-all-*.json")) {
        open my $h,'-|','jq','-c','--argjson','ids',encode_json(\%want),
            '.issues[]|select($ids[.key])|[.key,.fields.description]',$file or die $!;
        while (<$h>) {
            my ($q,$text)=@{decode_json($_)};
            $text//='';
            die $q if $seen{$q}++ || sha256_hex(encode_utf8($text)) ne $want{$q};
            for my $v (adjacent($text)) {
                my $key=join("\t",$q,@$v[0..2]);
                die "unregistered frame $q" unless $allowed{$key};
                $out{"$key\t$v->[3]"}++;
            }
        }
        close $h or die $!;
        usleep 80000;
    }
    die 'incomplete' unless keys(%seen)==271;
    write_lines(\%out);
}
run(@ARGV) unless caller;
1;
