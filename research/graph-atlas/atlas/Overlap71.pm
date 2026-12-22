package Overlap71;
use strict;
use warnings FATAL => 'all';
use Exporter 'import';
use Digest::SHA qw(sha256_hex);
our @EXPORT_OK=qw(tokens pack_rows compare_rows);
my @keys=qw(fields raw words source after);

sub tokens {
    my ($r,$new)=@_;
    my @channels;
    for my $name (@keys) {
        my @v;
        if ($name eq 'after') {
            @v=map {sha256_hex($_)} split / /,$r->{after} if $new;
        } else {
            @v=split / /,$r->{$name.'_sha256'};
        }
        die 'format' if grep {!/^[a-f0-9]{64}$/} @v;
        die 'multiplicity' if @v>1 && $name!~/^(source|after)$/;
        die 'missing evidence' if !@v && ($name eq 'raw' || ($name eq 'fields' && $new) || ($name eq 'source' && !$new));
        push @channels,[sort @v];
    }
    if ($new) {
        for my $key (qw(before after)) {
            my @ids=split / /,$r->{$key};
            die 'object' if grep {!/^[a-f0-9]{40}$/} @ids;
            my %seen;
            die 'objects' if grep {$seen{$_}++} @ids;
            die 'count' if !@ids != !$r->{files} || @ids>$r->{files};
        }
        die 'source' unless join(' ',sort map {sha256_hex($_)} split / /,$r->{before}) eq $r->{source_sha256};
    }
    return \@channels;
}

sub pack_rows {
    my ($rows,$width)=@_;
    die 'width' unless $width==12 || $width==64;
    my @out;
    for my $r (@$rows) {
        my $items=tokens($r,1);
        push @out,join('.', map {join('',map {substr($_,0,$width)} @$_)} @$items);
    }
    return join('-',@out);
}

sub compare_rows {
    my ($history,$wire,$n,$width)=@_;
    die 'width' unless $width==12 || $width==64;
    my (%prior,%panel,@items,%old);
    for my $h (@$history) {
        my $channels=tokens($h,0);
        for my $i (0..$#keys) {
            for my $v (@{$channels->[$i]}) {
                $prior{$i}{substr($v,0,$width)}=1;
                $old{$i}++;
            }
        }
    }
    my @lines=split /-/,$wire,-1;
    die 'rows' unless @lines==$n && $n;
    for my $id (0..$#lines) {
        my @fields=split /\./,$lines[$id],-1;
        die 'channels' unless @fields==@keys;
        for my $i (0..$#keys) {
            my $s=$fields[$i];
            die 'digest' if $s=~/[^a-f0-9]/ || length($s)%$width;
            die 'missing' if !$s && $i<2;
            die 'many' if $i<3 && length($s)>$width;
            die 'source pair' if $i==4 && !length($s)!=!length($fields[3]);
            my $k=$i==4 ? 3 : $i;
            while ($s=~/(.{$width})/g) {
                push @{$items[$i]},[$id,$1];
                $panel{$k}{$1}{$id}=1;
            }
        }
    }
    my @counts;
    for my $i (0..$#keys) {
        my $k=$i==4 ? 3 : $i;
        my (%known,%peer,%present);
        for my $row (@{$items[$i]//=[]}) {
            my ($id,$value)=@$row;
            $present{$id}=1;
            $known{$id}=1 if $prior{$k}{$value};
            $peer{$id}=1 if keys(%{$panel{$k}{$value}})>1;
        }
        push @counts,join(',', $keys[$i],scalar @$history,$old{$k}//0,$n,scalar keys %present,
            scalar @{$items[$i]},scalar keys %known,scalar keys %peer);
    }
    return join("\n",@counts)."\n";
}
1;
